import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RubricPoint(BaseModel):
    criterion: str = Field(min_length=1)
    weight: float = Field(gt=0.0, le=1.0)


class TaskQuestionUpsert(BaseModel):
    id: uuid.UUID | None = None
    order_no: int = Field(ge=1)
    question_type: str = Field(pattern="^(single_choice|true_false|short_answer)$")
    chapter_code: str = Field(min_length=1, max_length=64)
    knowledge_tag: str = Field(min_length=1, max_length=128)
    stem: str = Field(min_length=1)
    options: list[str] | None = None
    correct_answer: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    rubric: list[dict[str, Any]] | None = None
    source_ref: str | None = Field(default=None, max_length=255)


class TeacherQuestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    order_no: int
    question_type: str
    chapter_code: str
    knowledge_tag: str
    stem: str
    options: list[str] | None
    correct_answer: str
    explanation: str
    rubric: list[dict[str, Any]] | None
    source_ref: str | None


class TeacherTaskUpdateRequest(BaseModel):
    guide_markdown: str | None = None
    deadline_at: datetime | None = None
    questions: list[TaskQuestionUpsert] | None = None


class PublishTaskRequest(BaseModel):
    published: bool


class TeacherTaskDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lesson_id: uuid.UUID
    lesson_no: int
    kind: str
    status: str
    guide_markdown: str | None
    deadline_at: datetime | None
    published_at: datetime | None
    questions: list[TeacherQuestionRead]


class LessonTasksBundle(BaseModel):
    lesson_no: int
    preview: TeacherTaskDetail | None
    review: TeacherTaskDetail | None


class StudentQuestionPromptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_no: int
    question_type: str
    chapter_code: str
    knowledge_tag: str
    stem: str
    options: list[str] | None


class StudentQuestionResultRead(StudentQuestionPromptRead):
    attempt_id: uuid.UUID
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


class StudentSubmissionSummary(BaseModel):
    id: uuid.UUID
    status: str
    preclass_question: str | None
    objective_score_rate: float
    total_score_rate: float
    pending_mistake_count: int
    submitted_at: datetime
    completed_at: datetime | None


class StudentTaskSummaryCard(BaseModel):
    task_id: uuid.UUID
    lesson_id: uuid.UUID
    lesson_no: int
    week_no: int
    lesson_date: str
    weekday: int
    period_code: str
    classroom: str
    chapters_summary: str
    kind: str
    published_at: datetime | None
    deadline_at: datetime | None
    submission: StudentSubmissionSummary | None


class StudentHomeTimelineResponse(BaseModel):
    current_lesson_no: int | None
    next_lesson_no: int | None
    tasks: list[StudentTaskSummaryCard]


class StudentTaskDetail(BaseModel):
    task_id: uuid.UUID
    lesson_no: int
    week_no: int
    lesson_date: str
    chapters_summary: str
    teaching_requirements: str
    kind: str
    guide_markdown: str | None
    deadline_at: datetime | None
    published_at: datetime | None
    submission: StudentSubmissionSummary | None
    questions: list[StudentQuestionPromptRead] | list[StudentQuestionResultRead]


class QuestionAnswerInput(BaseModel):
    question_id: uuid.UUID
    answer_text: str = ""
    answer_image_file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=6)


class SubmitTaskRequest(BaseModel):
    preclass_question: str | None = Field(default=None, max_length=1000)
    answers: list[QuestionAnswerInput]
