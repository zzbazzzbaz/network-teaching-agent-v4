import uuid

from fastapi import APIRouter, Header, Query, Request, status
from fastapi.responses import StreamingResponse

from app.api.deps import ChatServiceDep, VerifiedUserDep
from app.schemas.conversations import (
    ConversationDetailRead,
    ConversationSummaryRead,
    CreateConversationRequest,
)

router = APIRouter(tags=["conversations"])


@router.get("/api/conversations")
async def list_conversations(
    user: VerifiedUserDep,
    service: ChatServiceDep,
    scene: str | None = Query(default=None),
) -> list[ConversationSummaryRead]:
    return await service.list_conversations(user, scene=scene)


@router.post("/api/conversations", status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: CreateConversationRequest,
    user: VerifiedUserDep,
    service: ChatServiceDep,
) -> ConversationDetailRead:
    return await service.create_conversation(user, payload)


@router.get("/api/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: uuid.UUID,
    user: VerifiedUserDep,
    service: ChatServiceDep,
) -> ConversationDetailRead:
    return await service.get_conversation(user, conversation_id)


@router.delete("/api/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    user: VerifiedUserDep,
    service: ChatServiceDep,
) -> None:
    await service.delete_conversation(user, conversation_id)


@router.post("/api/chat")
async def stream_chat(
    request: Request,
    user: VerifiedUserDep,
    service: ChatServiceDep,
    accept: str | None = Header(default=None),
) -> StreamingResponse:
    raw_body = await request.body()
    prepared = await service.prepare_chat_stream(user, raw_body, accept)
    return StreamingResponse(
        prepared.body_stream,
        media_type=prepared.media_type,
        headers=prepared.headers,
    )
