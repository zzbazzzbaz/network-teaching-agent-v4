import asyncio
import uuid
from datetime import UTC, datetime

from app.core.constants import (
    MISTAKE_STATUS_PENDING,
    QUESTION_TYPE_SHORT_ANSWER,
    SUBMISSION_STATUS_COMPLETED,
    SUBMISSION_STATUS_PENDING_FIX,
    TASK_KIND_PREVIEW,
    TASK_KIND_REVIEW,
    TASK_STATUS_DRAFT,
    TASK_STATUS_PUBLISHED,
)
from app.db.models import Lesson, LessonTask, QuestionAttempt, TaskQuestion, TaskSubmission, User
from app.infra.clients.oss_client import OssClient
from app.infra.repositories.course import CourseRepository
from app.infra.repositories.files import FileRepository
from app.infra.repositories.submissions import SubmissionRepository
from app.infra.repositories.tasks import TaskRepository
from app.schemas.tasks import (
    LessonTasksBundle,
    PublishTaskRequest,
    StudentHomeTimelineResponse,
    StudentQuestionPromptRead,
    StudentQuestionResultRead,
    StudentSubmissionSummary,
    StudentTaskDetail,
    StudentTaskSummaryCard,
    SubmitTaskRequest,
    TeacherQuestionRead,
    TeacherTaskDetail,
    TeacherTaskUpdateRequest,
)
from app.services.exceptions import BadRequestError, ConflictError, NotFoundError
from app.services.grading_service import GradingService
from app.services.schedule_service import compute_current_and_next_lesson


def _validate_kind(kind: str) -> str:
    if kind not in {TASK_KIND_PREVIEW, TASK_KIND_REVIEW}:
        raise BadRequestError("任务类型仅支持 preview 或 review")
    return kind


class TaskService:
    def __init__(
        self,
        course: CourseRepository,
        tasks: TaskRepository,
        submissions: SubmissionRepository,
        files: FileRepository,
        oss: OssClient,
        grading: GradingService | None = None,
    ) -> None:
        self._course = course
        self._tasks = tasks
        self._submissions = submissions
        self._files = files
        self._oss = oss
        self._grading = grading

    async def _get_lesson_or_404(self, lesson_no: int) -> Lesson:
        lesson = await self._course.get_lesson_by_no(lesson_no)
        if lesson is None:
            raise NotFoundError(f"第 {lesson_no} 讲课程不存在")
        return lesson

    async def _build_teacher_task_detail(
        self,
        lesson_no: int,
        task: LessonTask,
    ) -> TeacherTaskDetail:
        questions = await self._tasks.list_questions(task.id)
        return TeacherTaskDetail(
            id=task.id,
            lesson_id=task.lesson_id,
            lesson_no=lesson_no,
            kind=task.kind,
            status=task.status,
            guide_markdown=task.guide_markdown,
            deadline_at=task.deadline_at,
            published_at=task.published_at,
            questions=[TeacherQuestionRead.model_validate(q) for q in questions],
        )

    async def get_teacher_lesson_tasks(self, lesson_no: int) -> LessonTasksBundle:
        lesson = await self._get_lesson_or_404(lesson_no)
        preview = await self._tasks.get_task_by_lesson_kind(lesson.id, TASK_KIND_PREVIEW)
        review = await self._tasks.get_task_by_lesson_kind(lesson.id, TASK_KIND_REVIEW)
        return LessonTasksBundle(
            lesson_no=lesson_no,
            preview=await self._build_teacher_task_detail(lesson_no, preview) if preview else None,
            review=await self._build_teacher_task_detail(lesson_no, review) if review else None,
        )

    async def upsert_teacher_task(
        self,
        lesson_no: int,
        kind: str,
        payload: TeacherTaskUpdateRequest,
    ) -> TeacherTaskDetail:
        _validate_kind(kind)
        lesson = await self._get_lesson_or_404(lesson_no)
        task = await self._tasks.get_task_by_lesson_kind(lesson.id, kind)
        if task is None:
            task = await self._tasks.add_task(
                LessonTask(
                    lesson_id=lesson.id,
                    kind=kind,
                    status=TASK_STATUS_DRAFT,
                    guide_markdown=payload.guide_markdown,
                    deadline_at=payload.deadline_at,
                )
            )
        else:
            if payload.guide_markdown is not None:
                task.guide_markdown = payload.guide_markdown
            if payload.deadline_at is not None:
                task.deadline_at = payload.deadline_at

        if payload.questions is not None:
            new_questions = [
                TaskQuestion(
                    id=q.id or uuid.uuid4(),
                    task_id=task.id,
                    order_no=q.order_no,
                    question_type=q.question_type,
                    chapter_code=q.chapter_code,
                    knowledge_tag=q.knowledge_tag,
                    stem=q.stem,
                    options=q.options,
                    correct_answer=q.correct_answer,
                    explanation=q.explanation,
                    rubric=q.rubric,
                    source_ref=q.source_ref,
                )
                for q in payload.questions
            ]
            await self._tasks.replace_questions(task.id, new_questions)

        return await self._build_teacher_task_detail(lesson_no, task)

    async def set_publish_status(
        self,
        lesson_no: int,
        kind: str,
        payload: PublishTaskRequest,
    ) -> TeacherTaskDetail:
        _validate_kind(kind)
        lesson = await self._get_lesson_or_404(lesson_no)
        task = await self._tasks.get_task_by_lesson_kind(lesson.id, kind)
        if task is None:
            raise NotFoundError("请先生成或创建该讲任务草稿后再发布")

        if payload.published:
            questions = await self._tasks.list_questions(task.id)
            if not questions:
                raise BadRequestError("任务至少需要包含 1 道题目后才能发布")
            task.status = TASK_STATUS_PUBLISHED
            task.published_at = task.published_at or datetime.now(UTC)
        else:
            task.status = TASK_STATUS_DRAFT
            task.published_at = None

        return await self._build_teacher_task_detail(lesson_no, task)

    async def delete_question(self, question_id: uuid.UUID) -> None:
        question = await self._tasks.get_question(question_id)
        if question is None:
            raise NotFoundError("题目不存在")
        await self._tasks.delete_question(question)

    async def list_student_timeline(self, student: User) -> StudentHomeTimelineResponse:
        lessons = await self._course.list_lessons()
        published_tasks = await self._tasks.list_published_tasks()
        submissions = await self._submissions.list_submissions_by_student(student.id)

        lesson_by_id = {lesson.id: lesson for lesson in lessons}
        sub_by_task = {sub.task_id: sub for sub in submissions}
        current_no, next_no = compute_current_and_next_lesson(lessons)

        cards: list[StudentTaskSummaryCard] = []
        for task in published_tasks:
            lesson = lesson_by_id.get(task.lesson_id)
            if lesson is None:
                continue
            sub = sub_by_task.get(task.id)
            cards.append(
                StudentTaskSummaryCard(
                    task_id=task.id,
                    lesson_id=lesson.id,
                    lesson_no=lesson.lesson_no,
                    week_no=lesson.week_no,
                    lesson_date=lesson.lesson_date,
                    weekday=lesson.weekday,
                    period_code=lesson.period_code,
                    classroom=lesson.classroom,
                    chapters_summary=lesson.chapters_summary,
                    kind=task.kind,
                    published_at=task.published_at,
                    deadline_at=task.deadline_at,
                    submission=StudentSubmissionSummary.model_validate(sub, from_attributes=True)
                    if sub
                    else None,
                )
            )
        cards.sort(key=lambda c: (c.lesson_no, 0 if c.kind == TASK_KIND_PREVIEW else 1))
        return StudentHomeTimelineResponse(
            current_lesson_no=current_no,
            next_lesson_no=next_no,
            tasks=cards,
        )

    async def _build_student_task_detail(
        self,
        lesson: Lesson,
        task: LessonTask,
        submission: TaskSubmission | None,
    ) -> StudentTaskDetail:
        questions = await self._tasks.list_questions(task.id)
        if submission is None:
            prompt_questions = [StudentQuestionPromptRead.model_validate(q) for q in questions]
            return StudentTaskDetail(
                task_id=task.id,
                lesson_no=lesson.lesson_no,
                week_no=lesson.week_no,
                lesson_date=lesson.lesson_date,
                chapters_summary=lesson.chapters_summary,
                teaching_requirements=lesson.teaching_requirements,
                kind=task.kind,
                guide_markdown=task.guide_markdown,
                deadline_at=task.deadline_at,
                published_at=task.published_at,
                submission=None,
                questions=prompt_questions,
            )

        attempts = await self._submissions.list_attempts_by_submission(submission.id)
        attempt_by_qid = {att.task_question_id: att for att in attempts if att.task_question_id}

        all_file_ids: list[uuid.UUID] = []
        for att in attempts:
            for raw_fid in att.answer_image_file_ids or []:
                try:
                    all_file_ids.append(uuid.UUID(str(raw_fid)))
                except ValueError:
                    continue

        url_by_fid: dict[str, str] = {}
        if all_file_ids:
            files = await self._files.list_by_ids(all_file_ids)
            urls = await asyncio.gather(*(self._oss.presign_get(f.oss_key) for f in files))
            url_by_fid = {str(f.id): u for f, u in zip(files, urls, strict=True)}

        result_questions: list[StudentQuestionResultRead] = []
        for q in questions:
            att = attempt_by_qid.get(q.id)
            img_ids = [str(x) for x in (att.answer_image_file_ids if att else [])]
            img_urls = [url_by_fid[fid] for fid in img_ids if fid in url_by_fid]
            result_questions.append(
                StudentQuestionResultRead(
                    id=q.id,
                    order_no=q.order_no,
                    question_type=q.question_type,
                    chapter_code=q.chapter_code,
                    knowledge_tag=q.knowledge_tag,
                    stem=q.stem,
                    options=q.options,
                    attempt_id=att.id if att else uuid.uuid4(),
                    correct_answer=q.correct_answer,
                    explanation=q.explanation,
                    rubric=q.rubric,
                    answer_text=att.answer_text if att else "",
                    answer_image_file_ids=img_ids,
                    answer_image_urls=img_urls,
                    verdict=att.verdict if att else "unanswered",
                    score_rate=att.score_rate if att else 0.0,
                    ai_feedback=att.ai_feedback if att else "",
                    mistake_status=att.mistake_status if att else "none",
                )
            )

        return StudentTaskDetail(
            task_id=task.id,
            lesson_no=lesson.lesson_no,
            week_no=lesson.week_no,
            lesson_date=lesson.lesson_date,
            chapters_summary=lesson.chapters_summary,
            teaching_requirements=lesson.teaching_requirements,
            kind=task.kind,
            guide_markdown=task.guide_markdown,
            deadline_at=task.deadline_at,
            published_at=task.published_at,
            submission=StudentSubmissionSummary.model_validate(submission, from_attributes=True),
            questions=result_questions,
        )

    async def get_student_task_detail(
        self,
        student: User,
        task_id: uuid.UUID,
    ) -> StudentTaskDetail:
        task = await self._tasks.get_task(task_id)
        if task is None or task.status != TASK_STATUS_PUBLISHED:
            raise NotFoundError("学习任务不存在或尚未发布")
        lesson = await self._course.get_lesson(task.lesson_id)
        if lesson is None:
            raise NotFoundError("关联课次不存在")
        submission = await self._submissions.get_submission(task.id, student.id)
        return await self._build_student_task_detail(lesson, task, submission)

    async def submit_student_task(
        self,
        student: User,
        task_id: uuid.UUID,
        payload: SubmitTaskRequest,
    ) -> StudentTaskDetail:
        if self._grading is None:
            raise BadRequestError("批改服务未初始化")
        task = await self._tasks.get_task(task_id)
        if task is None or task.status != TASK_STATUS_PUBLISHED:
            raise NotFoundError("学习任务不存在或尚未发布")
        lesson = await self._course.get_lesson(task.lesson_id)
        if lesson is None:
            raise NotFoundError("关联课次不存在")
        if await self._submissions.get_submission(task.id, student.id) is not None:
            raise ConflictError("该任务已提交作答，不可重复提交")

        questions = await self._tasks.list_questions(task.id)
        if not questions:
            raise BadRequestError("该任务暂无题目")

        submission_id = uuid.uuid4()
        answers_by_qid = {ans.question_id: ans for ans in payload.answers}
        outcomes = await self._grading.grade_submission(
            student_id=student.id,
            submission_id=submission_id,
            questions=questions,
            answers_by_qid=answers_by_qid,
        )

        obj_scores = [
            o.score_rate for o in outcomes if o.question.question_type != QUESTION_TYPE_SHORT_ANSWER
        ]
        all_scores = [o.score_rate for o in outcomes]
        pending_count = sum(1 for o in outcomes if o.mistake_status == MISTAKE_STATUS_PENDING)

        obj_rate = round(sum(obj_scores) / len(obj_scores), 4) if obj_scores else 1.0
        total_rate = round(sum(all_scores) / len(all_scores), 4) if all_scores else 0.0
        now = datetime.now(UTC)
        status = (
            SUBMISSION_STATUS_COMPLETED if pending_count == 0 else SUBMISSION_STATUS_PENDING_FIX
        )

        submission = await self._submissions.add_submission(
            TaskSubmission(
                id=submission_id,
                task_id=task.id,
                student_id=student.id,
                status=status,
                preclass_question=(payload.preclass_question or "").strip() or None,
                objective_score_rate=obj_rate,
                total_score_rate=total_rate,
                pending_mistake_count=pending_count,
                submitted_at=now,
                completed_at=now if pending_count == 0 else None,
            )
        )

        attempts = [
            QuestionAttempt(
                student_id=student.id,
                source_kind=task.kind,
                submission_id=submission.id,
                task_question_id=o.question.id,
                chapter_code=o.question.chapter_code,
                knowledge_tag=o.question.knowledge_tag,
                question_snapshot={
                    "order_no": o.question.order_no,
                    "question_type": o.question.question_type,
                    "stem": o.question.stem,
                    "options": o.question.options,
                    "correct_answer": o.question.correct_answer,
                    "explanation": o.question.explanation,
                    "rubric": o.question.rubric,
                    "source_ref": o.question.source_ref,
                    "lesson_no": lesson.lesson_no,
                },
                answer_text=o.answer_text,
                answer_image_file_ids=[str(fid) for fid in o.image_file_ids],
                verdict=o.verdict,
                score_rate=o.score_rate,
                ai_feedback=o.ai_feedback,
                mistake_status=o.mistake_status,
            )
            for o in outcomes
        ]
        await self._submissions.add_attempts(attempts)
        return await self._build_student_task_detail(lesson, task, submission)
