import asyncio
import re
import uuid
from dataclasses import dataclass

from pydantic_ai import Agent, BinaryContent

from app.core.config import Settings
from app.core.constants import (
    GRADER_CONCURRENCY,
    MISTAKE_STATUS_NONE,
    MISTAKE_STATUS_PENDING,
    QUESTION_TYPE_SHORT_ANSWER,
    QUESTION_TYPE_SINGLE_CHOICE,
    QUESTION_TYPE_TRUE_FALSE,
    VERDICT_CORRECT,
    VERDICT_PARTIAL,
    VERDICT_WRONG,
)
from app.db.models import TaskQuestion
from app.infra.clients.observability import flush_observability, trace_agent_run
from app.infra.clients.oss_client import OssClient
from app.infra.repositories.files import FileRepository
from app.schemas.tasks import QuestionAnswerInput
from app.services.agents.grader_agent import (
    SubjectiveGradeOutput,
    build_grader_prompt,
    create_grader_agent,
)
from app.services.exceptions import BadRequestError, ForbiddenError

_TRUE_TOKENS = frozenset({"正确", "对", "是", "T", "TRUE", "√"})
_FALSE_TOKENS = frozenset({"错误", "错", "否", "F", "FALSE", "×"})
_CHOICE_PREFIX_RE = re.compile(r"^([A-Za-z])(?:[\.\、\:\)\s]|$)")


def normalize_objective_answer(question_type: str, raw: str) -> str:
    cleaned = raw.strip()
    upper = cleaned.upper()
    if question_type == QUESTION_TYPE_TRUE_FALSE:
        if upper in _TRUE_TOKENS:
            return "TRUE"
        if upper in _FALSE_TOKENS:
            return "FALSE"
        return upper
    if question_type == QUESTION_TYPE_SINGLE_CHOICE:
        match = _CHOICE_PREFIX_RE.match(cleaned)
        if match:
            return match.group(1).upper()
        return upper
    return cleaned


@dataclass(slots=True)
class GradedQuestionOutcome:
    question: TaskQuestion
    answer_text: str
    image_file_ids: list[uuid.UUID]
    verdict: str
    score_rate: float
    ai_feedback: str
    mistake_status: str


class GradingService:
    def __init__(
        self,
        settings: Settings,
        files: FileRepository,
        oss: OssClient,
        grader_agent: Agent[None, SubjectiveGradeOutput] | None = None,
    ) -> None:
        self._settings = settings
        self._files = files
        self._oss = oss
        self._grader_agent = grader_agent

    def _get_grader_agent(self) -> Agent[None, SubjectiveGradeOutput]:
        if self._grader_agent is None:
            self._grader_agent = create_grader_agent(self._settings)
        return self._grader_agent

    @staticmethod
    def grade_objective(question: TaskQuestion, raw_answer: str) -> tuple[str, float, str, str]:
        expected = normalize_objective_answer(question.question_type, question.correct_answer)
        actual = normalize_objective_answer(question.question_type, raw_answer)
        if actual and actual == expected:
            return (
                VERDICT_CORRECT,
                1.0,
                f"回答正确。{question.explanation}",
                MISTAKE_STATUS_NONE,
            )
        label = raw_answer.strip() or "未作答"
        return (
            VERDICT_WRONG,
            0.0,
            f"你的作答为「{label}」，标准答案为「{question.correct_answer}」。{question.explanation}",
            MISTAKE_STATUS_PENDING,
        )

    async def _load_student_images(
        self,
        student_id: uuid.UUID,
        file_ids: list[uuid.UUID],
    ) -> list[BinaryContent]:
        if not file_ids:
            return []
        records = await self._files.list_by_ids(file_ids)
        record_map = {r.id: r for r in records}
        for fid in file_ids:
            rec = record_map.get(fid)
            if rec is None:
                raise BadRequestError(f"作答图片文件不存在: {fid}")
            if rec.uploader_id != student_id:
                raise ForbiddenError("无权使用他人上传的作答图片")

        raw_list = await asyncio.gather(
            *(self._oss.get_bytes(record_map[fid].oss_key) for fid in file_ids)
        )
        return [
            BinaryContent(data=raw, media_type=record_map[fid].mime_type)
            for fid, raw in zip(file_ids, raw_list, strict=True)
        ]

    async def _grade_subjective(
        self,
        *,
        student_id: uuid.UUID,
        question: TaskQuestion,
        answer_input: QuestionAnswerInput,
        semaphore: asyncio.Semaphore,
    ) -> GradedQuestionOutcome:
        text = answer_input.answer_text.strip()
        image_ids = answer_input.answer_image_file_ids
        if not text and not image_ids:
            return GradedQuestionOutcome(
                question=question,
                answer_text="",
                image_file_ids=[],
                verdict=VERDICT_WRONG,
                score_rate=0.0,
                ai_feedback="未提交文字或手写解题图片。",
                mistake_status=MISTAKE_STATUS_PENDING,
            )

        images = await self._load_student_images(student_id, image_ids)
        prompt_parts = build_grader_prompt(
            stem=question.stem,
            correct_answer=question.correct_answer,
            rubric=question.rubric,
            student_text=text,
            images=images,
        )
        agent = self._get_grader_agent()
        async with semaphore:
            run_result = await agent.run(prompt_parts)
        output = run_result.output
        score = max(0.0, min(1.0, float(output.score_rate)))
        if score >= 0.99:
            verdict = VERDICT_CORRECT
            score = 1.0
            mistake_status = MISTAKE_STATUS_NONE
        elif score <= 0.01:
            verdict = VERDICT_WRONG
            score = 0.0
            mistake_status = MISTAKE_STATUS_PENDING
        else:
            verdict = VERDICT_PARTIAL
            mistake_status = MISTAKE_STATUS_PENDING

        return GradedQuestionOutcome(
            question=question,
            answer_text=text,
            image_file_ids=image_ids,
            verdict=verdict,
            score_rate=round(score, 4),
            ai_feedback=output.feedback.strip(),
            mistake_status=mistake_status,
        )

    async def grade_submission(
        self,
        *,
        student_id: uuid.UUID,
        submission_id: uuid.UUID,
        questions: list[TaskQuestion],
        answers_by_qid: dict[uuid.UUID, QuestionAnswerInput],
    ) -> list[GradedQuestionOutcome]:
        outcomes_by_qid: dict[uuid.UUID, GradedQuestionOutcome] = {}
        subjective_jobs: list[tuple[TaskQuestion, QuestionAnswerInput]] = []

        for question in questions:
            ans = answers_by_qid.get(
                question.id,
                QuestionAnswerInput(
                    question_id=question.id, answer_text="", answer_image_file_ids=[]
                ),
            )
            if question.question_type == QUESTION_TYPE_SHORT_ANSWER:
                subjective_jobs.append((question, ans))
            else:
                verdict, score, feedback, mistake_status = self.grade_objective(
                    question, ans.answer_text
                )
                outcomes_by_qid[question.id] = GradedQuestionOutcome(
                    question=question,
                    answer_text=ans.answer_text.strip(),
                    image_file_ids=ans.answer_image_file_ids,
                    verdict=verdict,
                    score_rate=score,
                    ai_feedback=feedback,
                    mistake_status=mistake_status,
                )

        if subjective_jobs:
            semaphore = asyncio.Semaphore(GRADER_CONCURRENCY)
            try:
                with trace_agent_run(
                    name="subjective-grader",
                    user_id=str(student_id),
                    session_id=str(submission_id),
                    tags=["grader", "multimodal"],
                    metadata={"question_count": len(subjective_jobs)},
                ):
                    results = await asyncio.gather(
                        *(
                            self._grade_subjective(
                                student_id=student_id,
                                question=q,
                                answer_input=a,
                                semaphore=semaphore,
                            )
                            for q, a in subjective_jobs
                        )
                    )
                for res in results:
                    outcomes_by_qid[res.question.id] = res
            finally:
                await flush_observability()

        return [outcomes_by_qid[q.id] for q in questions]
