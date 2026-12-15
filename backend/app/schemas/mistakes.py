import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class MistakeItemRead(BaseModel):
    attempt_id: uuid.UUID
    source_kind: str
    submission_id: uuid.UUID | None
    chapter_code: str
    knowledge_tag: str
    question_type: str
    lesson_no: int | None
    stem: str
    options: list[str] | None
    correct_answer: str
    explanation: str
    rubric: list[dict[str, Any]] | None
    answer_text: str
    answer_image_file_ids: list[str]
    answer_image_urls: list[str]
    verdict: str
    score_rate: float
    ai_feedback: str
    mistake_status: str
    created_at: datetime
    resolved_at: datetime | None


class QuizAnswerRequest(BaseModel):
    answer_text: str = Field(min_length=1, max_length=200)


class QuizAnswerResponse(BaseModel):
    attempt_id: uuid.UUID
    is_correct: bool
    verdict: str
    correct_answer: str
    explanation: str
    ai_feedback: str
    mistake_status: str
