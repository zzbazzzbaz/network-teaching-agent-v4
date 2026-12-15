import asyncio
import uuid

from app.core.constants import (
    AGENT_TUTOR,
    MISTAKE_STATUS_NONE,
    MISTAKE_STATUS_PENDING,
    SCENE_MISTAKE_FIX,
    VERDICT_CORRECT,
    VERDICT_WRONG,
)
from app.db.models import Conversation, User
from app.infra.clients.oss_client import OssClient
from app.infra.repositories.conversations import ConversationRepository
from app.infra.repositories.files import FileRepository
from app.infra.repositories.submissions import SubmissionRepository
from app.schemas.conversations import ConversationDetailRead
from app.schemas.mistakes import MistakeItemRead, QuizAnswerResponse
from app.services.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.services.grading_service import normalize_objective_answer


class MistakeService:
    def __init__(
        self,
        submissions: SubmissionRepository,
        conversations: ConversationRepository,
        files: FileRepository,
        oss: OssClient,
    ) -> None:
        self._submissions = submissions
        self._conversations = conversations
        self._files = files
        self._oss = oss

    async def list_mistakes(
        self,
        student: User,
        *,
        chapter_code: str | None = None,
        question_type: str | None = None,
        mistake_status: str | None = None,
    ) -> list[MistakeItemRead]:
        attempts = await self._submissions.list_attempts_by_student(
            student.id,
            mistake_only=True,
            chapter_code=chapter_code,
            mistake_status=mistake_status,
        )
        filtered = [
            a
            for a in attempts
            if not question_type or a.question_snapshot.get("question_type") == question_type
        ]

        all_fids: list[uuid.UUID] = []
        for att in filtered:
            for raw_fid in att.answer_image_file_ids or []:
                try:
                    all_fids.append(uuid.UUID(str(raw_fid)))
                except ValueError:
                    continue

        url_by_fid: dict[str, str] = {}
        if all_fids:
            files = await self._files.list_by_ids(all_fids)
            urls = await asyncio.gather(*(self._oss.presign_get(f.oss_key) for f in files))
            url_by_fid = {str(f.id): u for f, u in zip(files, urls, strict=True)}

        items: list[MistakeItemRead] = []
        for att in filtered:
            snap = att.question_snapshot
            img_ids = [str(x) for x in (att.answer_image_file_ids or [])]
            img_urls = [url_by_fid[fid] for fid in img_ids if fid in url_by_fid]
            items.append(
                MistakeItemRead(
                    attempt_id=att.id,
                    source_kind=att.source_kind,
                    submission_id=att.submission_id,
                    chapter_code=att.chapter_code,
                    knowledge_tag=att.knowledge_tag,
                    question_type=str(snap.get("question_type", "short_answer")),
                    lesson_no=snap.get("lesson_no"),
                    stem=str(snap.get("stem", "")),
                    options=snap.get("options"),
                    correct_answer=str(snap.get("correct_answer", "")),
                    explanation=str(snap.get("explanation", "")),
                    rubric=snap.get("rubric"),
                    answer_text=att.answer_text,
                    answer_image_file_ids=img_ids,
                    answer_image_urls=img_urls,
                    verdict=att.verdict,
                    score_rate=att.score_rate,
                    ai_feedback=att.ai_feedback,
                    mistake_status=att.mistake_status,
                    created_at=att.created_at,
                    resolved_at=att.resolved_at,
                )
            )
        return items

    async def open_tutor_session(
        self,
        student: User,
        attempt_id: uuid.UUID,
    ) -> ConversationDetailRead:
        attempt = await self._submissions.get_attempt(attempt_id)
        if attempt is None:
            raise NotFoundError("错题记录不存在")
        if attempt.student_id != student.id:
            raise ForbiddenError("无权访问他人的错题订正")

        conv = await self._conversations.get_by_bound_attempt(student.id, attempt.id)
        if conv is None:
            title = f"错题订正：{attempt.knowledge_tag[:24]}"
            conv = await self._conversations.add(
                Conversation(
                    user_id=student.id,
                    agent_kind=AGENT_TUTOR,
                    scene=SCENE_MISTAKE_FIX,
                    bound_attempt_id=attempt.id,
                    title=title,
                    messages=[],
                    ui_messages=[],
                )
            )
        return ConversationDetailRead.model_validate(conv)

    async def answer_chat_quiz(
        self,
        student: User,
        attempt_id: uuid.UUID,
        answer_text: str,
    ) -> QuizAnswerResponse:
        attempt = await self._submissions.get_attempt(attempt_id)
        if attempt is None:
            raise NotFoundError("随堂小测题目不存在")
        if attempt.student_id != student.id:
            raise ForbiddenError("无权提交他人随堂小测")
        if attempt.source_kind != "chat_quiz":
            raise BadRequestError("该作答记录不是随堂小测")

        snap = attempt.question_snapshot
        qtype = str(snap.get("question_type", "single_choice"))
        expected_raw = str(snap.get("correct_answer", ""))
        explanation = str(snap.get("explanation", ""))

        expected = normalize_objective_answer(qtype, expected_raw)
        actual = normalize_objective_answer(qtype, answer_text)
        is_correct = bool(actual and actual == expected)

        attempt.answer_text = answer_text.strip()
        if is_correct:
            attempt.verdict = VERDICT_CORRECT
            attempt.score_rate = 1.0
            attempt.ai_feedback = f"回答正确。{explanation}"
            attempt.mistake_status = MISTAKE_STATUS_NONE
        else:
            attempt.verdict = VERDICT_WRONG
            attempt.score_rate = 0.0
            attempt.ai_feedback = f"选择有误，正确答案是 {expected_raw}。{explanation}"
            attempt.mistake_status = MISTAKE_STATUS_PENDING

        return QuizAnswerResponse(
            attempt_id=attempt.id,
            is_correct=is_correct,
            verdict=attempt.verdict,
            correct_answer=expected_raw,
            explanation=explanation,
            ai_feedback=attempt.ai_feedback,
            mistake_status=attempt.mistake_status,
        )
