import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import ModelMessage

from app.core.config import Settings
from app.core.constants import (
    MISTAKE_STATUS_NONE,
    MISTAKE_STATUS_RESOLVED,
    SUBMISSION_STATUS_COMPLETED,
    VERDICT_UNANSWERED,
)
from app.db.models import QuestionAttempt, User
from app.infra.clients.oss_client import OssClient
from app.infra.unit_of_work import UnitOfWork
from app.services.agents.capabilities import StepPersistenceCapability
from app.services.agents.model_factory import build_chat_model
from app.services.textbook_service import TextbookService

TUTOR_SYSTEM_INSTRUCTIONS = (
    "你是《计算机网络原理》课程的「苏格拉底伴学导师 Agent」。\n\n"
    "教学原则与硬约束：\n"
    "1. 苏格拉底启发式引导（严禁直接给答案）：\n"
    "   - 在错题订正、教材追问或答疑提问时，不要直接把标准答案或完整计算结果复述给学生。\n"
    "   - 先诊断学生卡住的概念或公式环节，用简明问题拆解思路；可调用 `read_textbook_section` /\n"
    "     `search_textbook` 引用谢希仁第 8 版权威概念，或画 Mermaid 协议时序/状态图帮助理解。\n"
    "2. 随堂单题检测规范（`quiz_student`）：\n"
    "   - 需要 1 道客观小题检验学生是否掌握时调用 `quiz_student` 下发检测卡片。\n"
    "   - 切勿在对话文本中预先剧透该随堂题的正确答案！等学生提交并判分后再点评。\n"
    "3. 错题订正通关闭环（`mark_mistake_resolved`）：\n"
    "   - 若当前对话绑定了待订正错题，仅当学生自己写出正确推导或答对检验追问、\n"
    "     明确展现出理解错因后，才可调用 `mark_mistake_resolved` 解锁“已订正”。\n"
    "   - 学生未真正理解前，禁止提前调用 `mark_mistake_resolved`。\n"
    "4. 输出格式约束：\n"
    "   - 仅允许输出标准 Markdown、KaTeX 公式（$...$ / $$...$$）与标准 Mermaid 图表\n"
    "     （flowchart / sequenceDiagram / stateDiagram-v2）；严禁输出自定义 HTML 或 iframe。"
)

QUIZ_KEY_INSTRUCTIONS = (
    "根据给出的计算机网络选择题或判断题，给出准确的标准答案与简明解析。"
    "若为 single_choice（单选题），correct_answer 仅输出正确选项字母（如 A/B/C/D）；"
    "若为 true_false（判断题），correct_answer 输出与选项一致的“正确”或“错误”。"
)


class QuizKeyOutput(BaseModel):
    correct_answer: str = Field(min_length=1)
    explanation: str = Field(min_length=1)


@dataclass(slots=True)
class StudentTutorDeps:
    user: User
    conversation_id: uuid.UUID
    scene: str
    bound_attempt_id: uuid.UUID | None
    bound_lesson_id: uuid.UUID | None
    uow: UnitOfWork
    oss: OssClient
    textbook: TextbookService
    settings: Settings
    persist_step: Callable[[list[ModelMessage]], Awaitable[None]] | None = None


def create_tutor_agent(settings: Settings) -> Agent[StudentTutorDeps, str]:
    agent = Agent(
        build_chat_model(settings),
        deps_type=StudentTutorDeps,
        instructions=TUTOR_SYSTEM_INSTRUCTIONS,
        capabilities=[StepPersistenceCapability()],
    )
    quiz_key_agent = Agent(
        build_chat_model(settings),
        instructions=QUIZ_KEY_INSTRUCTIONS,
        output_type=QuizKeyOutput,
        retries=2,
    )

    @agent.instructions
    async def inject_scene_context(ctx: RunContext[StudentTutorDeps]) -> str:
        blocks: list[str] = []
        async with ctx.deps.uow.begin() as repos:
            if ctx.deps.bound_attempt_id is not None:
                att = await repos.submissions.get_attempt(ctx.deps.bound_attempt_id)
                if att is not None and att.student_id == ctx.deps.user.id:
                    snap = att.question_snapshot
                    blocks.append(
                        f"【当前绑定错题订正上下文（attempt_id={att.id}，"
                        f"当前状态={att.mistake_status}）】\n"
                        f"- 章节与考点：{att.chapter_code} / {att.knowledge_tag}\n"
                        f"- 题干：{snap.get('stem', '')}\n"
                        f"- 选项：{snap.get('options')}\n"
                        f"- 学生错误作答：{att.answer_text or '（见手写图片/未作答）'}\n"
                        f"- 此前批改反馈：{att.ai_feedback}\n"
                        "- [仅供导师内部掌握，严禁直接念给学生] "
                        f"参考答案：{snap.get('correct_answer', '')}；"
                        f"参考解析：{snap.get('explanation', '')}"
                    )
            if ctx.deps.bound_lesson_id is not None:
                lesson = await repos.course.get_lesson(ctx.deps.bound_lesson_id)
                if lesson is not None:
                    blocks.append(
                        f"【当前关联课次】第 {lesson.lesson_no} 讲（{lesson.lesson_date}）\n"
                        f"- 授课章节：{lesson.chapters_summary}\n"
                        f"- 教学要求：{lesson.teaching_requirements}"
                    )
        return "\n\n".join(blocks)

    @agent.tool
    async def list_textbook_toc(
        ctx: RunContext[StudentTutorDeps],
        chapter_keyword: str | None = None,
    ) -> list[dict[str, Any]]:
        toc = ctx.deps.textbook.get_toc()
        if chapter_keyword:
            kw = chapter_keyword.strip().lower()
            toc = [c for c in toc if kw in c.chapter.lower()]
        return [c.model_dump(mode="json") for c in toc]

    @agent.tool
    async def read_textbook_section(
        ctx: RunContext[StudentTutorDeps],
        section_id: str,
    ) -> dict[str, Any]:
        return ctx.deps.textbook.get_section(section_id).model_dump(mode="json")

    @agent.tool
    async def search_textbook(
        ctx: RunContext[StudentTutorDeps],
        query: str,
        limit: int = 6,
    ) -> list[dict[str, Any]]:
        hits = ctx.deps.textbook.search_textbook(query, limit=min(max(limit, 1), 10))
        return [h.model_dump(mode="json") for h in hits]

    @agent.tool
    async def search_practice_questions(
        ctx: RunContext[StudentTutorDeps],
        query: str,
        chapter_filter: str | None = None,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        hits = ctx.deps.textbook.search_exam408(
            query, chapter_filter=chapter_filter, limit=min(max(limit, 1), 6)
        )
        return [h.model_dump(mode="json") for h in hits]

    @agent.tool
    async def quiz_student(
        ctx: RunContext[StudentTutorDeps],
        chapter_code: str,
        knowledge_tag: str,
        question_type: Literal["single_choice", "true_false"],
        stem: str,
        options: list[str],
    ) -> dict[str, Any]:
        opts_text = "\n".join(options)
        resolved = await quiz_key_agent.run(
            f"题型：{question_type}\n题干：{stem}\n选项：\n{opts_text}"
        )
        key_data = resolved.output
        async with ctx.deps.uow.begin() as repos:
            attempt = await repos.submissions.add_attempt(
                QuestionAttempt(
                    student_id=ctx.deps.user.id,
                    source_kind="chat_quiz",
                    conversation_id=ctx.deps.conversation_id,
                    chapter_code=chapter_code,
                    knowledge_tag=knowledge_tag,
                    question_snapshot={
                        "question_type": question_type,
                        "stem": stem,
                        "options": options,
                        "correct_answer": key_data.correct_answer.strip(),
                        "explanation": key_data.explanation.strip(),
                    },
                    answer_text="",
                    answer_image_file_ids=[],
                    verdict=VERDICT_UNANSWERED,
                    score_rate=0.0,
                    ai_feedback="",
                    mistake_status=MISTAKE_STATUS_NONE,
                )
            )
            attempt_id = str(attempt.id)

        return {
            "attempt_id": attempt_id,
            "question_type": question_type,
            "chapter_code": chapter_code,
            "knowledge_tag": knowledge_tag,
            "stem": stem,
            "options": options,
        }

    @agent.tool
    async def mark_mistake_resolved(
        ctx: RunContext[StudentTutorDeps],
        resolution_summary: str,
        attempt_id: str | None = None,
    ) -> dict[str, Any]:
        target_id = uuid.UUID(attempt_id) if attempt_id else ctx.deps.bound_attempt_id
        if target_id is None:
            return {"error": "当前对话未绑定待订正错题，请指定 attempt_id"}

        async with ctx.deps.uow.begin() as repos:
            att = await repos.submissions.get_attempt(target_id)
            if att is None or att.student_id != ctx.deps.user.id:
                return {"error": "错题记录不存在或无权限"}
            now = datetime.now(UTC)
            att.mistake_status = MISTAKE_STATUS_RESOLVED
            att.resolved_at = now
            summary = resolution_summary.strip()
            if summary:
                att.ai_feedback = f"{att.ai_feedback}\n\n[订正通关] {summary}".strip()

            remaining = 0
            submission_completed = False
            if att.submission_id is not None:
                remaining = await repos.submissions.count_pending_mistakes(att.submission_id)
                sub = await repos.submissions.get_submission_by_id(att.submission_id)
                if sub is not None:
                    sub.pending_mistake_count = remaining
                    if remaining == 0:
                        sub.status = SUBMISSION_STATUS_COMPLETED
                        sub.completed_at = now
                        submission_completed = True

        return {
            "attempt_id": str(target_id),
            "mistake_status": MISTAKE_STATUS_RESOLVED,
            "remaining_pending_mistakes": remaining,
            "submission_completed": submission_completed,
        }

    return agent
