import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ConversationSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent_kind: str
    scene: str
    bound_attempt_id: uuid.UUID | None
    bound_lesson_id: uuid.UUID | None
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationDetailRead(ConversationSummaryRead):
    ui_messages: list[dict[str, Any]]


class CreateConversationRequest(BaseModel):
    agent_kind: str = Field(pattern="^(teacher_copilot|student_tutor)$")
    scene: str = Field(
        default="free_chat",
        pattern="^(workbench|mistake_fix|textbook_ask|free_chat)$",
    )
    bound_attempt_id: uuid.UUID | None = None
    bound_lesson_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=120)
