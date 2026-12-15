import json
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent, BinaryContent

from app.core.config import Settings
from app.services.agents.model_factory import build_vision_model

GRADER_INSTRUCTIONS = (
    "你是《计算机网络原理》课程主观题智能阅卷助教。"
    "请结合题干、标准答案、评分要点（Rubric）、学生文字作答及手写解题照片进行严格公正的多模态批改。\n"
    "要求：\n"
    "1. score_rate 必须在 0.0 到 1.0 之间，按评分要点逐点给分。\n"
    "2. 仅当全部核心步骤和最终结论均正确时 score_rate=1.0 且 verdict='correct'；\n"
    "   部分步骤正确则 0 < score_rate < 1 且 verdict='partial'；\n"
    "   完全错误、答非所问或未作答则 score_rate=0.0 且 verdict='wrong'。\n"
    "3. feedback 用简洁中文写出逐条得分点评价与纠偏提示，支持 LaTeX 公式（$...$）。"
)


class SubjectiveGradeOutput(BaseModel):
    verdict: Literal["correct", "partial", "wrong"]
    score_rate: float = Field(ge=0.0, le=1.0)
    feedback: str = Field(min_length=1)


def create_grader_agent(settings: Settings) -> Agent[None, SubjectiveGradeOutput]:
    return Agent(
        build_vision_model(settings),
        instructions=GRADER_INSTRUCTIONS,
        output_type=SubjectiveGradeOutput,
        retries=2,
    )


def build_grader_prompt(
    *,
    stem: str,
    correct_answer: str,
    rubric: list[dict[str, Any]] | None,
    student_text: str,
    images: list[BinaryContent],
) -> list[str | BinaryContent]:
    rubric_text = json.dumps(rubric or [], ensure_ascii=False)
    prompt = (
        f"【题干】\n{stem}\n\n"
        f"【标准答案】\n{correct_answer}\n\n"
        f"【评分要点】\n{rubric_text}\n\n"
        f"【学生文字作答】\n{student_text or '（学生未输入文字，作答内容见下方手写图片）'}\n"
    )
    parts: list[str | BinaryContent] = [prompt, *images]
    return parts
