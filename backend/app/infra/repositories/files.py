import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import UploadedFile


class FileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, item: UploadedFile) -> UploadedFile:
        self._session.add(item)
        await self._session.flush()
        return item

    async def get(self, file_id: uuid.UUID) -> UploadedFile | None:
        return await self._session.get(UploadedFile, file_id)

    async def list_by_ids(self, file_ids: list[uuid.UUID]) -> list[UploadedFile]:
        if not file_ids:
            return []
        rows = await self._session.scalars(
            select(UploadedFile).where(UploadedFile.id.in_(file_ids))
        )
        return list(rows.all())

    async def list_latest_by_purposes(
        self,
        purposes: list[str],
        limit: int = 10,
    ) -> list[UploadedFile]:
        rows = await self._session.scalars(
            select(UploadedFile)
            .where(UploadedFile.purpose.in_(purposes))
            .order_by(UploadedFile.created_at.desc())
            .limit(limit)
        )
        return list(rows.all())
