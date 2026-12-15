import uuid
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from app.core.constants import (
    MISTAKE_STATUS_NONE,
    QUESTION_TYPE_SHORT_ANSWER,
    ROLE_STUDENT,
    SUBMISSION_STATUS_COMPLETED,
    SUBMISSION_STATUS_PENDING_FIX,
    TASK_KIND_PREVIEW,
    TASK_KIND_REVIEW,
    VERDICT_CORRECT,
)
from app.db.models import LessonTask, QuestionAttempt, TaskQuestion, TaskSubmission, User
from app.infra.repositories.conversations import ConversationRepository
from app.infra.repositories.course import CourseRepository
from app.infra.repositories.submissions import SubmissionRepository
from app.infra.repositories.tasks import TaskRepository
from app.infra.repositories.users import UserRepository
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    LessonAnalyticsDetailResponse,
    LessonAnalyticsRow,
    PreclassQuestionRemark,
    QuestionStatItem,
    SaveBriefingRequest,
    StudentConversationBrief,
    StudentDetailResponse,
    StudentMistakeBrief,
    StudentProgressBrief,
    StudentSubmissionRecord,
    TaskMetricSummary,
)
from app.services.exceptions import NotFoundError
from app.services.grading_service import normalize_objective_answer


class AnalyticsService:
    def __init__(
        self,
        users: UserRepository,
        course: CourseRepository,
        tasks: TaskRepository,
        submissions: SubmissionRepository,
        conversations: ConversationRepository,
    ) -> None:
        self._users = users
        self._course = course
        self._tasks = tasks
        self._submissions = submissions
        self._conversations = conversations

    @staticmethod
    def _summarize_task(
        task: LessonTask | None,
        question_count: int,
        subs: list[TaskSubmission],
        active_student_count: int,
    ) -> TaskMetricSummary | None:
        if task is None:
            return None
        sub_count = len(subs)
        comp_count = sum(1 for s in subs if s.status == SUBMISSION_STATUS_COMPLETED)
        denom = active_student_count if active_student_count > 0 else 1
        avg_score = (
            round(sum(s.total_score_rate for s in subs) / sub_count, 4) if sub_count else 0.0
        )
        return TaskMetricSummary(
            task_id=task.id,
            status=task.status,
            question_count=question_count,
            submitted_count=sub_count,
            completed_count=comp_count,
            submission_rate=round(sub_count / denom, 4) if active_student_count else 0.0,
            completion_rate=round(comp_count / denom, 4) if active_student_count else 0.0,
            avg_score_rate=avg_score,
        )

    async def get_overview(self) -> AnalyticsOverviewResponse:
        students = [s for s in await self._users.list_by_role(ROLE_STUDENT) if s.is_active]
        lessons = await self._course.list_lessons()
        all_tasks = await self._tasks.list_all_tasks()
        all_questions = await self._tasks.list_questions_for_tasks([t.id for t in all_tasks])
        all_subs = await self._submissions.list_all_submissions()

        q_count_by_task = Counter(q.task_id for q in all_questions)
        subs_by_task: dict[uuid.UUID, list[TaskSubmission]] = {}
        for sub in all_subs:
            subs_by_task.setdefault(sub.task_id, []).append(sub)
        task_map: dict[tuple[uuid.UUID, str], LessonTask] = {
            (t.lesson_id, t.kind): t for t in all_tasks
        }

        rows: list[LessonAnalyticsRow] = []
        active_cnt = len(students)
        for lesson in lessons:
            ptask = task_map.get((lesson.id, TASK_KIND_PREVIEW))
            rtask = task_map.get((lesson.id, TASK_KIND_REVIEW))
            rows.append(
                LessonAnalyticsRow(
                    lesson_no=lesson.lesson_no,
                    week_no=lesson.week_no,
                    lesson_date=lesson.lesson_date,
                    chapters_summary=lesson.chapters_summary,
                    has_briefing=lesson.preclass_briefing is not None,
                    preview=self._summarize_task(
                        ptask,
                        q_count_by_task.get(ptask.id, 0) if ptask else 0,
                        subs_by_task.get(ptask.id, []) if ptask else [],
                        active_cnt,
                    ),
                    review=self._summarize_task(
                        rtask,
                        q_count_by_task.get(rtask.id, 0) if rtask else 0,
                        subs_by_task.get(rtask.id, []) if rtask else [],
                        active_cnt,
                    ),
                )
            )
        return AnalyticsOverviewResponse(active_student_count=active_cnt, lessons=rows)

    @staticmethod
    def _build_question_stats(
        questions: list[TaskQuestion],
        attempts: list[QuestionAttempt],
    ) -> list[QuestionStatItem]:
        att_by_qid: dict[uuid.UUID, list[QuestionAttempt]] = {}
        for att in attempts:
            if att.task_question_id:
                att_by_qid.setdefault(att.task_question_id, []).append(att)

        stats: list[QuestionStatItem] = []
        for q in questions:
            q_atts = att_by_qid.get(q.id, [])
            cnt = len(q_atts)
            correct_cnt = sum(1 for a in q_atts if a.verdict == VERDICT_CORRECT)
            avg_score = round(sum(a.score_rate for a in q_atts) / cnt, 4) if cnt else 0.0
            dist: dict[str, int] = {}
            if q.question_type != QUESTION_TYPE_SHORT_ANSWER:
                counter = Counter(
                    normalize_objective_answer(q.question_type, a.answer_text) or "未选"
                    for a in q_atts
                )
                dist = dict(counter.most_common())
            stats.append(
                QuestionStatItem(
                    question_id=q.id,
                    order_no=q.order_no,
                    question_type=q.question_type,
                    chapter_code=q.chapter_code,
                    knowledge_tag=q.knowledge_tag,
                    stem=q.stem,
                    attempt_count=cnt,
                    correct_count=correct_cnt,
                    accuracy_rate=round(correct_cnt / cnt, 4) if cnt else 0.0,
                    avg_score_rate=avg_score,
                    option_distribution=dist,
                )
            )
        return stats

    async def get_lesson_detail(self, lesson_no: int) -> LessonAnalyticsDetailResponse:
        lesson = await self._course.get_lesson_by_no(lesson_no)
        if lesson is None:
            raise NotFoundError(f"第 {lesson_no} 讲不存在")

        students = [s for s in await self._users.list_by_role(ROLE_STUDENT) if s.is_active]
        student_map: dict[uuid.UUID, User] = {s.id: s for s in students}

        ptask = await self._tasks.get_task_by_lesson_kind(lesson.id, TASK_KIND_PREVIEW)
        rtask = await self._tasks.get_task_by_lesson_kind(lesson.id, TASK_KIND_REVIEW)

        p_questions = await self._tasks.list_questions(ptask.id) if ptask else []
        r_questions = await self._tasks.list_questions(rtask.id) if rtask else []

        p_subs = await self._submissions.list_submissions_by_task(ptask.id) if ptask else []
        r_subs = await self._submissions.list_submissions_by_task(rtask.id) if rtask else []

        p_atts = (
            await self._submissions.list_attempts_by_task_questions([q.id for q in p_questions])
            if p_questions
            else []
        )
        r_atts = (
            await self._submissions.list_attempts_by_task_questions([q.id for q in r_questions])
            if r_questions
            else []
        )

        preclass_remarks: list[PreclassQuestionRemark] = []
        for sub in p_subs:
            if not sub.preclass_question:
                continue
            st = student_map.get(sub.student_id)
            if st is None:
                continue
            preclass_remarks.append(
                PreclassQuestionRemark(
                    student_id=st.id,
                    username=st.username,
                    display_name=st.display_name,
                    content=sub.preclass_question,
                    submitted_at=sub.submitted_at,
                )
            )

        p_sub_ids = {s.student_id for s in p_subs}
        r_sub_by_sid = {s.student_id: s for s in r_subs}

        pending_map: dict[uuid.UUID, StudentProgressBrief] = {}
        for sub in p_subs + r_subs:
            if sub.status == SUBMISSION_STATUS_PENDING_FIX and sub.student_id in student_map:
                st = student_map[sub.student_id]
                prev = pending_map.get(st.id)
                if prev is None:
                    pending_map[st.id] = StudentProgressBrief(
                        student_id=st.id,
                        username=st.username,
                        display_name=st.display_name,
                        submission_status=sub.status,
                        pending_mistake_count=sub.pending_mistake_count,
                        total_score_rate=sub.total_score_rate,
                    )
                else:
                    prev.pending_mistake_count += sub.pending_mistake_count
        pending_students = list(pending_map.values())

        not_p = [
            StudentProgressBrief(
                student_id=s.id,
                username=s.username,
                display_name=s.display_name,
                submission_status=None,
                pending_mistake_count=0,
                total_score_rate=None,
            )
            for s in students
            if s.id not in p_sub_ids
        ]
        not_r = [
            StudentProgressBrief(
                student_id=s.id,
                username=s.username,
                display_name=s.display_name,
                submission_status=None,
                pending_mistake_count=0,
                total_score_rate=None,
            )
            for s in students
            if s.id not in r_sub_by_sid
        ]

        return LessonAnalyticsDetailResponse(
            lesson_no=lesson.lesson_no,
            week_no=lesson.week_no,
            lesson_date=lesson.lesson_date,
            chapters_summary=lesson.chapters_summary,
            teaching_requirements=lesson.teaching_requirements,
            active_student_count=len(students),
            preclass_briefing=lesson.preclass_briefing,
            preview_questions=self._build_question_stats(p_questions, p_atts),
            review_questions=self._build_question_stats(r_questions, r_atts),
            preclass_questions=preclass_remarks,
            pending_students=pending_students,
            not_submitted_preview_students=not_p,
            not_submitted_review_students=not_r,
        )

    async def save_preclass_briefing(
        self,
        lesson_no: int,
        payload: SaveBriefingRequest,
    ) -> dict[str, Any]:
        lesson = await self._course.get_lesson_by_no(lesson_no)
        if lesson is None:
            raise NotFoundError(f"第 {lesson_no} 讲不存在")
        data = {
            **payload.model_dump(),
            "generated_at": datetime.now(UTC).isoformat(),
        }
        lesson.preclass_briefing = data
        return data

    async def get_student_detail(self, student_id: uuid.UUID) -> StudentDetailResponse:
        student = await self._users.get(student_id)
        if student is None or student.role != ROLE_STUDENT:
            raise NotFoundError("学生不存在")

        lessons = await self._course.list_lessons()
        all_tasks = await self._tasks.list_all_tasks()
        subs = await self._submissions.list_submissions_by_student(student.id)
        attempts = await self._submissions.list_attempts_by_student(student.id)
        convs = await self._conversations.list_by_user(student.id)

        lesson_by_id = {lesson.id: lesson for lesson in lessons}
        task_by_id = {task.id: task for task in all_tasks}

        sub_records: list[StudentSubmissionRecord] = []
        for sub in subs:
            task = task_by_id.get(sub.task_id)
            lesson = lesson_by_id.get(task.lesson_id) if task else None
            if task is None or lesson is None:
                continue
            sub_records.append(
                StudentSubmissionRecord(
                    lesson_no=lesson.lesson_no,
                    kind=task.kind,
                    status=sub.status,
                    total_score_rate=sub.total_score_rate,
                    pending_mistake_count=sub.pending_mistake_count,
                    preclass_question=sub.preclass_question,
                    submitted_at=sub.submitted_at,
                    completed_at=sub.completed_at,
                )
            )
        sub_records.sort(key=lambda r: (r.lesson_no, 0 if r.kind == TASK_KIND_PREVIEW else 1))

        mistakes = [
            StudentMistakeBrief(
                attempt_id=a.id,
                source_kind=a.source_kind,
                chapter_code=a.chapter_code,
                knowledge_tag=a.knowledge_tag,
                stem=str(a.question_snapshot.get("stem", "")),
                verdict=a.verdict,
                mistake_status=a.mistake_status,
                answer_text=a.answer_text,
                ai_feedback=a.ai_feedback,
                created_at=a.created_at,
            )
            for a in attempts
            if a.mistake_status != MISTAKE_STATUS_NONE
        ]

        conv_briefs: list[StudentConversationBrief] = []
        for c in convs[:12]:
            full_conv = await self._conversations.get(c.id)
            turns: list[str] = []
            if full_conv and full_conv.ui_messages:
                for msg in full_conv.ui_messages[-4:]:
                    role = msg.get("role", "")
                    text_parts = [
                        str(p.get("text", "")).strip()
                        for p in (msg.get("parts") or [])
                        if isinstance(p, dict) and p.get("type") == "text"
                    ]
                    joined = " ".join(t for t in text_parts if t)
                    if joined:
                        turns.append(f"[{role}] {joined[:160]}")
            conv_briefs.append(
                StudentConversationBrief(
                    conversation_id=c.id,
                    scene=c.scene,
                    title=c.title,
                    updated_at=c.updated_at,
                    recent_turns=turns,
                )
            )

        return StudentDetailResponse(
            student_id=student.id,
            username=student.username,
            display_name=student.display_name,
            is_active=student.is_active,
            submissions=sub_records,
            mistakes=mistakes,
            conversations=conv_briefs,
        )
