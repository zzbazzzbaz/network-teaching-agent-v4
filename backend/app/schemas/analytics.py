import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TaskMetricSummary(BaseModel):
    task_id: uuid.UUID
    status: str
    question_count: int
    submitted_count: int
    completed_count: int
    submission_rate: float
    completion_rate: float
    avg_score_rate: float


class LessonAnalyticsRow(BaseModel):
    lesson_no: int
    week_no: int
    lesson_date: str
    chapters_summary: str
    has_briefing: bool
    preview: TaskMetricSummary | None
    review: TaskMetricSummary | None


class AnalyticsOverviewResponse(BaseModel):
    active_student_count: int
    lessons: list[LessonAnalyticsRow]


class QuestionStatItem(BaseModel):
    question_id: uuid.UUID
    order_no: int
    question_type: str
    chapter_code: str
    knowledge_tag: str
    stem: str
    attempt_count: int
    correct_count: int
    accuracy_rate: float
    avg_score_rate: float
    option_distribution: dict[str, int]


class PreclassQuestionRemark(BaseModel):
    student_id: uuid.UUID
    username: str
    display_name: str
    content: str
    submitted_at: datetime


class StudentProgressBrief(BaseModel):
    student_id: uuid.UUID
    username: str
    display_name: str
    submission_status: str | None
    pending_mistake_count: int
    total_score_rate: float | None


class LessonAnalyticsDetailResponse(BaseModel):
    lesson_no: int
    week_no: int
    lesson_date: str
    chapters_summary: str
    teaching_requirements: str
    active_student_count: int
    preclass_briefing: dict[str, Any] | None
    preview_questions: list[QuestionStatItem]
    review_questions: list[QuestionStatItem]
    preclass_questions: list[PreclassQuestionRemark]
    pending_students: list[StudentProgressBrief]
    not_submitted_preview_students: list[StudentProgressBrief]
    not_submitted_review_students: list[StudentProgressBrief]


class SaveBriefingRequest(BaseModel):
    summary_markdown: str = Field(min_length=1)
    top_weak_points: list[str] = Field(default_factory=list)
    clustered_questions: list[str] = Field(default_factory=list)
    teaching_suggestions: list[str] = Field(default_factory=list)


class StudentSubmissionRecord(BaseModel):
    lesson_no: int
    kind: str
    status: str
    total_score_rate: float
    pending_mistake_count: int
    preclass_question: str | None
    submitted_at: datetime
    completed_at: datetime | None


class StudentMistakeBrief(BaseModel):
    attempt_id: uuid.UUID
    source_kind: str
    chapter_code: str
    knowledge_tag: str
    stem: str
    verdict: str
    mistake_status: str
    answer_text: str
    ai_feedback: str
    created_at: datetime


class StudentConversationBrief(BaseModel):
    conversation_id: uuid.UUID
    scene: str
    title: str
    updated_at: datetime
    recent_turns: list[str]


class StudentDetailResponse(BaseModel):
    student_id: uuid.UUID
    username: str
    display_name: str
    is_active: bool
    submissions: list[StudentSubmissionRecord]
    mistakes: list[StudentMistakeBrief]
    conversations: list[StudentConversationBrief]
