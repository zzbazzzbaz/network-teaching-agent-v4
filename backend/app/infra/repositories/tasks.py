import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import TASK_STATUS_PUBLISHED
from app.db.models import LessonTask, TaskQuestion


class TaskRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_all_tasks(self) -> list[LessonTask]:
        rows = await self._session.scalars(select(LessonTask))
        return list(rows.all())

    async def list_published_tasks(self) -> list[LessonTask]:
        rows = await self._session.scalars(
            select(LessonTask).where(LessonTask.status == TASK_STATUS_PUBLISHED)
        )
        return list(rows.all())

    async def get_task(self, task_id: uuid.UUID) -> LessonTask | None:
        return await self._session.get(LessonTask, task_id)

    async def get_task_by_lesson_kind(
        self,
        lesson_id: uuid.UUID,
        kind: str,
    ) -> LessonTask | None:
        return await self._session.scalar(
            select(LessonTask).where(LessonTask.lesson_id == lesson_id, LessonTask.kind == kind)
        )

    async def add_task(self, task: LessonTask) -> LessonTask:
        self._session.add(task)
        await self._session.flush()
        return task

    async def list_questions(self, task_id: uuid.UUID) -> list[TaskQuestion]:
        rows = await self._session.scalars(
            select(TaskQuestion)
            .where(TaskQuestion.task_id == task_id)
            .order_by(TaskQuestion.order_no.asc())
        )
        return list(rows.all())

    async def list_questions_for_tasks(self, task_ids: list[uuid.UUID]) -> list[TaskQuestion]:
        if not task_ids:
            return []
        rows = await self._session.scalars(
            select(TaskQuestion)
            .where(TaskQuestion.task_id.in_(task_ids))
            .order_by(TaskQuestion.order_no.asc())
        )
        return list(rows.all())

    async def get_question(self, question_id: uuid.UUID) -> TaskQuestion | None:
        return await self._session.get(TaskQuestion, question_id)

    async def replace_questions(
        self,
        task_id: uuid.UUID,
        questions: list[TaskQuestion],
    ) -> list[TaskQuestion]:
        await self._session.execute(delete(TaskQuestion).where(TaskQuestion.task_id == task_id))
        self._session.add_all(questions)
        await self._session.flush()
        return questions

    async def add_question(self, question: TaskQuestion) -> TaskQuestion:
        self._session.add(question)
        await self._session.flush()
        return question

    async def delete_question(self, question: TaskQuestion) -> None:
        await self._session.delete(question)
        await self._session.flush()
