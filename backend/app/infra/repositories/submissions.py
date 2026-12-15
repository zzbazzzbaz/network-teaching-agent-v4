import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import MISTAKE_STATUS_NONE, MISTAKE_STATUS_PENDING
from app.db.models import QuestionAttempt, TaskSubmission


class SubmissionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_submission(
        self,
        task_id: uuid.UUID,
        student_id: uuid.UUID,
    ) -> TaskSubmission | None:
        return await self._session.scalar(
            select(TaskSubmission).where(
                TaskSubmission.task_id == task_id,
                TaskSubmission.student_id == student_id,
            )
        )

    async def get_submission_by_id(self, submission_id: uuid.UUID) -> TaskSubmission | None:
        return await self._session.get(TaskSubmission, submission_id)

    async def list_submissions_by_student(self, student_id: uuid.UUID) -> list[TaskSubmission]:
        rows = await self._session.scalars(
            select(TaskSubmission)
            .where(TaskSubmission.student_id == student_id)
            .order_by(TaskSubmission.submitted_at.desc())
        )
        return list(rows.all())

    async def list_submissions_by_task(self, task_id: uuid.UUID) -> list[TaskSubmission]:
        rows = await self._session.scalars(
            select(TaskSubmission)
            .where(TaskSubmission.task_id == task_id)
            .order_by(TaskSubmission.submitted_at.desc())
        )
        return list(rows.all())

    async def list_all_submissions(self) -> list[TaskSubmission]:
        rows = await self._session.scalars(select(TaskSubmission))
        return list(rows.all())

    async def add_submission(self, submission: TaskSubmission) -> TaskSubmission:
        self._session.add(submission)
        await self._session.flush()
        return submission

    async def get_attempt(self, attempt_id: uuid.UUID) -> QuestionAttempt | None:
        return await self._session.get(QuestionAttempt, attempt_id)

    async def list_attempts_by_submission(
        self,
        submission_id: uuid.UUID,
    ) -> list[QuestionAttempt]:
        rows = await self._session.scalars(
            select(QuestionAttempt)
            .where(QuestionAttempt.submission_id == submission_id)
            .order_by(QuestionAttempt.created_at.asc())
        )
        return list(rows.all())

    async def list_attempts_by_student(
        self,
        student_id: uuid.UUID,
        *,
        mistake_only: bool = False,
        chapter_code: str | None = None,
        mistake_status: str | None = None,
    ) -> list[QuestionAttempt]:
        stmt = select(QuestionAttempt).where(QuestionAttempt.student_id == student_id)
        if mistake_only:
            stmt = stmt.where(QuestionAttempt.mistake_status != MISTAKE_STATUS_NONE)
        if chapter_code:
            stmt = stmt.where(QuestionAttempt.chapter_code == chapter_code)
        if mistake_status:
            stmt = stmt.where(QuestionAttempt.mistake_status == mistake_status)
        rows = await self._session.scalars(stmt.order_by(QuestionAttempt.created_at.desc()))
        return list(rows.all())

    async def list_attempts_by_task_questions(
        self,
        question_ids: list[uuid.UUID],
    ) -> list[QuestionAttempt]:
        if not question_ids:
            return []
        rows = await self._session.scalars(
            select(QuestionAttempt).where(QuestionAttempt.task_question_id.in_(question_ids))
        )
        return list(rows.all())

    async def count_pending_mistakes(self, submission_id: uuid.UUID) -> int:
        count = await self._session.scalar(
            select(func.count())
            .select_from(QuestionAttempt)
            .where(
                QuestionAttempt.submission_id == submission_id,
                QuestionAttempt.mistake_status == MISTAKE_STATUS_PENDING,
            )
        )
        return int(count or 0)

    async def add_attempt(self, attempt: QuestionAttempt) -> QuestionAttempt:
        self._session.add(attempt)
        await self._session.flush()
        return attempt

    async def add_attempts(self, attempts: list[QuestionAttempt]) -> list[QuestionAttempt]:
        self._session.add_all(attempts)
        await self._session.flush()
        return attempts
