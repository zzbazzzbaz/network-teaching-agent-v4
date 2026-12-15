import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import ModelMessage

from app.core.config import Settings
from app.core.constants import TASK_KIND_PREVIEW, TASK_KIND_REVIEW
from app.db.models import LessonTask, TaskQuestion, User
from app.infra.clients.oss_client import OssClient
from app.infra.unit_of_work import UnitOfWork
from app.schemas.analytics import SaveBriefingRequest
from app.schemas.auth import StudentImportItem
from app.schemas.schedule import (
    ApplyScheduleRequest,
    InspectCourseFilesRequest,
    LessonScheduleInput,
    LessonUpdateRequest,
)
from app.schemas.tasks import PublishTaskRequest, TaskQuestionUpsert, TeacherTaskUpdateRequest
from app.services.agents.capabilities import StepPersistenceCapability
from app.services.agents.model_factory import build_chat_model
from app.services.analytics_service import AnalyticsService
from app.services.auth_service import AuthService
from app.services.schedule_service import ScheduleService
from app.services.task_service import TaskService
from app.services.textbook_service import TextbookService

TEACHER_SYSTEM_INSTRUCTIONS = (
    "你是《计算机网络原理》课程的「教研助教 Agent」，服务于任课教师的全流程教学工作台。\n\n"
    "你拥有三大核心职责与对应工作约束：\n"
    "1. 课程排课与授课计划协同（.xlsx + .docx）：\n"
    "   - 教师上传或提及课表（.xlsx）与授课计划（.docx）时，先调用 `inspect_course_files` 解析。\n"
    "   - 若课表含多个开课编号，必须先列出各开课编号、班级与理论课次数，请教师选定单一开课编号。\n"
    "   - 教师确认后按每次理论课（2 学时）将授课计划章节摘要与教学要求纯文本合理对齐，\n"
    "     调用 `build_teaching_schedule` 保存教学日程（无需映射静态教材节点 ID）。\n"
    "   - 支持自然语言调课，先调用 `get_teaching_schedule` 再调用 `update_lesson_schedule`。\n"
    "2. 按讲次出题、预览微调与发布：\n"
    "   - 出题前先调用 `get_teaching_schedule` 与 `read_textbook_sections` 查阅教材原文，\n"
    "     课后复习请调用 `search_exam408_questions` 参考 408 真题母题。\n"
    "   - 课前预习（preview）：200~400 字核心概念导读 `guide_markdown`（可配 Mermaid 图）+\n"
    "     3~5 道客观题（`single_choice` / `true_false`）。\n"
    "   - 课后复习（review）：5~8 道巩固题（含单选与带 `rubric` 评分要点的简答/计算题）。\n"
    "   - 调用 `generate_lesson_task_draft` 等工具保存或微调草稿，未经确认禁止擅自发布。\n"
    "3. 学情洞察、课前简报与学生账号管理：\n"
    "   - 查询完成率、错题分布或学生个体薄弱点时调用 `get_task_analytics` 或\n"
    "     `get_student_learning_detail`；课前教学简报整理后调用 `save_preclass_briefing` 保存。\n\n"
    "输出格式硬约束：\n"
    "- 全程使用精准精炼的中文；\n"
    "- 仅允许使用标准 Markdown、KaTeX 公式（$...$ / $$...$$）与标准 Mermaid 图表\n"
    "  （flowchart / sequenceDiagram / stateDiagram-v2）；严禁输出自定义 HTML 或 iframe。"
)


@dataclass(slots=True)
class TeacherAgentDeps:
    user: User
    conversation_id: uuid.UUID
    uow: UnitOfWork
    oss: OssClient
    textbook: TextbookService
    settings: Settings
    persist_step: Callable[[list[ModelMessage]], Awaitable[None]] | None = None


def create_teacher_agent(settings: Settings) -> Agent[TeacherAgentDeps, str]:
    agent = Agent(
        build_chat_model(settings),
        deps_type=TeacherAgentDeps,
        instructions=TEACHER_SYSTEM_INSTRUCTIONS,
        capabilities=[StepPersistenceCapability()],
    )

    @agent.tool
    async def inspect_course_files(
        ctx: RunContext[TeacherAgentDeps],
        timetable_file_id: str | None = None,
        syllabus_file_id: str | None = None,
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            tf_id = uuid.UUID(timetable_file_id) if timetable_file_id else None
            sf_id = uuid.UUID(syllabus_file_id) if syllabus_file_id else None
            if tf_id is None or sf_id is None:
                recent = await repos.files.list_latest_by_purposes(
                    ["timetable", "syllabus"],
                    limit=6,
                )
                for f in recent:
                    if f.purpose == "timetable" and tf_id is None:
                        tf_id = f.id
                    if f.purpose == "syllabus" and sf_id is None:
                        sf_id = f.id
            service = ScheduleService(repos.course, repos.tasks, repos.files, ctx.deps.oss)
            res = await service.inspect_files(
                InspectCourseFilesRequest(timetable_file_id=tf_id, syllabus_file_id=sf_id)
            )
            return {
                "timetable_file_id": str(tf_id) if tf_id else None,
                "syllabus_file_id": str(sf_id) if sf_id else None,
                **res.model_dump(mode="json"),
            }

    @agent.tool
    async def build_teaching_schedule(
        ctx: RunContext[TeacherAgentDeps],
        academic_term: str,
        course_code: str,
        course_name: str,
        cohort_label: str,
        teacher_name: str,
        lessons: list[LessonScheduleInput],
        syllabus_file_id: str | None = None,
        timetable_file_id: str | None = None,
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            service = ScheduleService(repos.course, repos.tasks, repos.files, ctx.deps.oss)
            res = await service.apply_schedule(
                ApplyScheduleRequest(
                    academic_term=academic_term,
                    course_code=course_code,
                    course_name=course_name,
                    cohort_label=cohort_label,
                    teacher_name=teacher_name,
                    syllabus_file_id=uuid.UUID(syllabus_file_id) if syllabus_file_id else None,
                    timetable_file_id=uuid.UUID(timetable_file_id) if timetable_file_id else None,
                    lessons=lessons,
                )
            )
            return res.model_dump(mode="json")

    @agent.tool
    async def get_teaching_schedule(ctx: RunContext[TeacherAgentDeps]) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            service = ScheduleService(repos.course, repos.tasks, repos.files, ctx.deps.oss)
            return (await service.get_overview()).model_dump(mode="json")

    @agent.tool
    async def update_lesson_schedule(
        ctx: RunContext[TeacherAgentDeps],
        lesson_no: int,
        week_no: int | None = None,
        lesson_date: str | None = None,
        weekday: int | None = None,
        period_code: str | None = None,
        classroom: str | None = None,
        chapters_summary: str | None = None,
        teaching_requirements: str | None = None,
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            service = ScheduleService(repos.course, repos.tasks, repos.files, ctx.deps.oss)
            res = await service.update_lesson(
                lesson_no,
                LessonUpdateRequest(
                    week_no=week_no,
                    lesson_date=lesson_date,
                    weekday=weekday,
                    period_code=period_code,
                    classroom=classroom,
                    chapters_summary=chapters_summary,
                    teaching_requirements=teaching_requirements,
                ),
            )
            return res.model_dump(mode="json")

    @agent.tool
    async def read_textbook_sections(
        ctx: RunContext[TeacherAgentDeps],
        query_or_section_id: str,
    ) -> dict[str, Any]:
        tb = ctx.deps.textbook
        if ".md" in query_or_section_id or "/" in query_or_section_id:
            try:
                return {
                    "mode": "section",
                    "section": tb.get_section(query_or_section_id).model_dump(mode="json"),
                }
            except Exception:
                pass
        hits = tb.search_textbook(query_or_section_id, limit=5)
        sections = [tb.get_section(h.section_id).model_dump(mode="json") for h in hits[:2]]
        return {
            "mode": "search",
            "hits": [h.model_dump(mode="json") for h in hits],
            "top_sections": sections,
        }

    @agent.tool
    async def search_exam408_questions(
        ctx: RunContext[TeacherAgentDeps],
        query: str,
        chapter_filter: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        hits = ctx.deps.textbook.search_exam408(
            query, chapter_filter=chapter_filter, limit=min(max(limit, 1), 10)
        )
        return [h.model_dump(mode="json") for h in hits]

    @agent.tool
    async def generate_lesson_task_draft(
        ctx: RunContext[TeacherAgentDeps],
        lesson_no: int,
        kind: Literal["preview", "review"],
        guide_markdown: str | None,
        questions: list[TaskQuestionUpsert],
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            service = TaskService(
                repos.course, repos.tasks, repos.submissions, repos.files, ctx.deps.oss
            )
            res = await service.upsert_teacher_task(
                lesson_no,
                kind,
                TeacherTaskUpdateRequest(guide_markdown=guide_markdown, questions=questions),
            )
            return res.model_dump(mode="json")

    @agent.tool
    async def upsert_task_question(
        ctx: RunContext[TeacherAgentDeps],
        lesson_no: int,
        kind: Literal["preview", "review"],
        question: TaskQuestionUpsert,
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            lesson = await repos.course.get_lesson_by_no(lesson_no)
            if lesson is None:
                return {"error": f"第 {lesson_no} 讲不存在"}
            task = await repos.tasks.get_task_by_lesson_kind(lesson.id, kind)
            if task is None:
                task = await repos.tasks.add_task(
                    LessonTask(lesson_id=lesson.id, kind=kind, status="draft")
                )
            existing = await repos.tasks.list_questions(task.id)
            target = next(
                (
                    q
                    for q in existing
                    if (question.id and q.id == question.id) or q.order_no == question.order_no
                ),
                None,
            )
            if target is None:
                created = await repos.tasks.add_question(
                    TaskQuestion(
                        task_id=task.id,
                        order_no=question.order_no,
                        question_type=question.question_type,
                        chapter_code=question.chapter_code,
                        knowledge_tag=question.knowledge_tag,
                        stem=question.stem,
                        options=question.options,
                        correct_answer=question.correct_answer,
                        explanation=question.explanation,
                        rubric=question.rubric,
                        source_ref=question.source_ref,
                    )
                )
                return {
                    "action": "created",
                    "question_id": str(created.id),
                    "order_no": created.order_no,
                }
            target.order_no = question.order_no
            target.question_type = question.question_type
            target.chapter_code = question.chapter_code
            target.knowledge_tag = question.knowledge_tag
            target.stem = question.stem
            target.options = question.options
            target.correct_answer = question.correct_answer
            target.explanation = question.explanation
            target.rubric = question.rubric
            target.source_ref = question.source_ref
            return {"action": "updated", "question_id": str(target.id), "order_no": target.order_no}

    @agent.tool
    async def delete_task_question(
        ctx: RunContext[TeacherAgentDeps],
        question_id: str,
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            q = await repos.tasks.get_question(uuid.UUID(question_id))
            if q is None:
                return {"error": "题目不存在"}
            task_id = q.task_id
            await repos.tasks.delete_question(q)
            remaining = await repos.tasks.list_questions(task_id)
            for idx, item in enumerate(remaining, start=1):
                item.order_no = idx
            return {"deleted_id": question_id, "remaining_count": len(remaining)}

    @agent.tool
    async def update_preview_guide(
        ctx: RunContext[TeacherAgentDeps],
        lesson_no: int,
        guide_markdown: str,
        kind: Literal["preview", "review"] = TASK_KIND_PREVIEW,
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            service = TaskService(
                repos.course, repos.tasks, repos.submissions, repos.files, ctx.deps.oss
            )
            chosen_kind = (
                kind if kind in {TASK_KIND_PREVIEW, TASK_KIND_REVIEW} else TASK_KIND_PREVIEW
            )
            res = await service.upsert_teacher_task(
                lesson_no,
                chosen_kind,
                TeacherTaskUpdateRequest(guide_markdown=guide_markdown),
            )
            return res.model_dump(mode="json")

    @agent.tool
    async def publish_lesson_task(
        ctx: RunContext[TeacherAgentDeps],
        lesson_no: int,
        kind: Literal["preview", "review"],
        published: bool = True,
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            service = TaskService(
                repos.course, repos.tasks, repos.submissions, repos.files, ctx.deps.oss
            )
            res = await service.set_publish_status(
                lesson_no, kind, PublishTaskRequest(published=published)
            )
            return res.model_dump(mode="json")

    @agent.tool
    async def get_task_analytics(
        ctx: RunContext[TeacherAgentDeps],
        lesson_no: int | None = None,
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            service = AnalyticsService(
                repos.users, repos.course, repos.tasks, repos.submissions, repos.conversations
            )
            if lesson_no is None:
                return (await service.get_overview()).model_dump(mode="json")
            return (await service.get_lesson_detail(lesson_no)).model_dump(mode="json")

    @agent.tool
    async def get_student_learning_detail(
        ctx: RunContext[TeacherAgentDeps],
        student_username_or_name: str,
    ) -> dict[str, Any]:
        keyword = student_username_or_name.strip().lower()
        async with ctx.deps.uow.begin() as repos:
            students = await repos.users.list_by_role("student")
            matched = [
                s
                for s in students
                if keyword == s.username.lower()
                or keyword in s.display_name.lower()
                or keyword in s.username.lower()
            ]
            if not matched:
                return {"error": f"未找到匹配学生: {student_username_or_name}"}
            service = AnalyticsService(
                repos.users, repos.course, repos.tasks, repos.submissions, repos.conversations
            )
            return (await service.get_student_detail(matched[0].id)).model_dump(mode="json")

    @agent.tool
    async def save_preclass_briefing(
        ctx: RunContext[TeacherAgentDeps],
        lesson_no: int,
        briefing: SaveBriefingRequest,
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            service = AnalyticsService(
                repos.users, repos.course, repos.tasks, repos.submissions, repos.conversations
            )
            return await service.save_preclass_briefing(lesson_no, briefing)

    @agent.tool
    async def manage_student_accounts(
        ctx: RunContext[TeacherAgentDeps],
        action: Literal["list", "batch_create", "reset_password", "set_active"],
        students: list[StudentImportItem] | None = None,
        username: str | None = None,
        is_active: bool | None = None,
    ) -> dict[str, Any]:
        async with ctx.deps.uow.begin() as repos:
            auth = AuthService(repos.users, ctx.deps.settings)
            if action == "list":
                rows = await auth.list_students()
                return {
                    "count": len(rows),
                    "students": [
                        {
                            "username": s.username,
                            "display_name": s.display_name,
                            "is_active": s.is_active,
                            "must_change_password": s.must_change_password,
                        }
                        for s in rows
                    ],
                }
            if action == "batch_create":
                res = await auth.batch_import_students(students or [])
                return res.model_dump(mode="json")
            if not username:
                return {"error": "请提供学号 username"}
            target = await repos.users.get_by_username(username.strip())
            if target is None:
                return {"error": f"学号 {username} 不存在"}
            if action == "reset_password":
                return (await auth.reset_student_password(target.id)).model_dump(mode="json")
            updated = await auth.set_student_active(target.id, bool(is_active))
            return {"username": updated.username, "is_active": updated.is_active}

    return agent
