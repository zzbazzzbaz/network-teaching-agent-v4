import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only

from app.db.models import Conversation


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, conversation_id: uuid.UUID) -> Conversation | None:
        return await self._session.get(Conversation, conversation_id)

    async def get_by_bound_attempt(
        self,
        user_id: uuid.UUID,
        attempt_id: uuid.UUID,
    ) -> Conversation | None:
        return await self._session.scalar(
            select(Conversation)
            .where(
                Conversation.user_id == user_id,
                Conversation.bound_attempt_id == attempt_id,
            )
            .order_by(Conversation.updated_at.desc())
        )

    async def list_by_user(
        self,
        user_id: uuid.UUID,
        *,
        agent_kind: str | None = None,
        scene: str | None = None,
    ) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .options(
                load_only(
                    Conversation.id,
                    Conversation.user_id,
                    Conversation.agent_kind,
                    Conversation.scene,
                    Conversation.bound_attempt_id,
                    Conversation.bound_lesson_id,
                    Conversation.title,
                    Conversation.created_at,
                    Conversation.updated_at,
                )
            )
            .where(Conversation.user_id == user_id)
        )
        if agent_kind:
            stmt = stmt.where(Conversation.agent_kind == agent_kind)
        if scene:
            stmt = stmt.where(Conversation.scene == scene)
        rows = await self._session.scalars(stmt.order_by(Conversation.updated_at.desc()))
        return list(rows.all())

    async def add(self, conv: Conversation) -> Conversation:
        self._session.add(conv)
        await self._session.flush()
        return conv

    async def delete(self, conv: Conversation) -> None:
        await self._session.delete(conv)
        await self._session.flush()
