import uuid

from fastapi import APIRouter, Query

from app.api.deps import MistakeServiceDep, VerifiedUserDep
from app.schemas.conversations import ConversationDetailRead
from app.schemas.mistakes import MistakeItemRead, QuizAnswerRequest, QuizAnswerResponse

router = APIRouter(prefix="/api/mistakes", tags=["mistakes"])


@router.get("")
async def list_mistakes(
    user: VerifiedUserDep,
    service: MistakeServiceDep,
    chapter_code: str | None = Query(default=None),
    question_type: str | None = Query(default=None),
    mistake_status: str | None = Query(default=None),
) -> list[MistakeItemRead]:
    return await service.list_mistakes(
        user,
        chapter_code=chapter_code,
        question_type=question_type,
        mistake_status=mistake_status,
    )


@router.post("/{attempt_id}/tutor-session")
async def open_mistake_tutor_session(
    attempt_id: uuid.UUID,
    user: VerifiedUserDep,
    service: MistakeServiceDep,
) -> ConversationDetailRead:
    return await service.open_tutor_session(user, attempt_id)


@router.post("/quiz/{attempt_id}/answer")
async def submit_chat_quiz_answer(
    attempt_id: uuid.UUID,
    payload: QuizAnswerRequest,
    user: VerifiedUserDep,
    service: MistakeServiceDep,
) -> QuizAnswerResponse:
    return await service.answer_chat_quiz(user, attempt_id, payload.answer_text)
