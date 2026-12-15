import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, user_id: uuid.UUID) -> User | None:
        return await self._session.get(User, user_id)

    async def get_by_username(self, username: str) -> User | None:
        return await self._session.scalar(select(User).where(User.username == username))

    async def list_by_role(self, role: str) -> list[User]:
        rows = await self._session.scalars(
            select(User).where(User.role == role).order_by(User.username.asc())
        )
        return list(rows.all())

    async def list_existing_usernames(self, usernames: list[str]) -> set[str]:
        if not usernames:
            return set()
        rows = await self._session.scalars(
            select(User.username).where(User.username.in_(usernames))
        )
        return set(rows.all())

    async def add(self, user: User) -> User:
        self._session.add(user)
        await self._session.flush()
        return user

    async def add_many(self, users: list[User]) -> list[User]:
        self._session.add_all(users)
        await self._session.flush()
        return users
