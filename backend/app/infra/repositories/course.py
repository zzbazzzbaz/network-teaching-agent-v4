import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CourseMeta, Lesson


class CourseRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_meta(self) -> CourseMeta | None:
        return await self._session.get(CourseMeta, 1)

    async def save_meta(self, meta: CourseMeta) -> CourseMeta:
        merged = await self._session.merge(meta)
        await self._session.flush()
        return merged

    async def list_lessons(self) -> list[Lesson]:
        rows = await self._session.scalars(select(Lesson).order_by(Lesson.lesson_no.asc()))
        return list(rows.all())

    async def get_lesson(self, lesson_id: uuid.UUID) -> Lesson | None:
        return await self._session.get(Lesson, lesson_id)

    async def get_lesson_by_no(self, lesson_no: int) -> Lesson | None:
        return await self._session.scalar(select(Lesson).where(Lesson.lesson_no == lesson_no))

    async def replace_lessons(self, lessons: list[Lesson]) -> list[Lesson]:
        await self._session.execute(delete(Lesson))
        self._session.add_all(lessons)
        await self._session.flush()
        return lessons
