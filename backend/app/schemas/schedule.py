import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ParsedTimetableSession(BaseModel):
    lesson_no: int
    week_no: int
    lesson_date: str
    weekday: int
    period_code: str
    classroom: str
    content_brief: str | None = None


class ParsedTimetableOffering(BaseModel):
    course_code: str
    academic_term: str
    course_name: str
    cohort_label: str
    teacher_name: str
    theory_session_count: int
    total_credit_hours: int
    sessions: list[ParsedTimetableSession]


class ParsedSyllabusRow(BaseModel):
    week_hint: str
    chapters_summary: str
    teaching_requirements: str
    hours_text: str


class ParsedSyllabusSection(BaseModel):
    header_lines: list[str]
    rows: list[ParsedSyllabusRow]


class InspectCourseFilesRequest(BaseModel):
    timetable_file_id: uuid.UUID | None = None
    syllabus_file_id: uuid.UUID | None = None


class InspectCourseFilesResponse(BaseModel):
    offerings: list[ParsedTimetableOffering]
    syllabus_sections: list[ParsedSyllabusSection]
    syllabus_paragraphs: list[str]


class LessonScheduleInput(BaseModel):
    lesson_no: int = Field(ge=1, le=64)
    week_no: int = Field(ge=1, le=30)
    lesson_date: str = Field(min_length=8, max_length=16)
    weekday: int = Field(ge=1, le=7)
    period_code: str = Field(min_length=1, max_length=16)
    classroom: str = Field(min_length=1, max_length=64)
    chapters_summary: str = Field(min_length=1)
    teaching_requirements: str = Field(min_length=1)
    credit_hours: int = Field(default=2, ge=1, le=8)


class ApplyScheduleRequest(BaseModel):
    academic_term: str = Field(min_length=1, max_length=64)
    course_code: str = Field(min_length=1, max_length=64)
    course_name: str = Field(min_length=1, max_length=128)
    cohort_label: str = Field(min_length=1, max_length=128)
    teacher_name: str = Field(min_length=1, max_length=64)
    syllabus_file_id: uuid.UUID | None = None
    timetable_file_id: uuid.UUID | None = None
    lessons: list[LessonScheduleInput] = Field(min_length=1, max_length=64)


class LessonUpdateRequest(BaseModel):
    week_no: int | None = Field(default=None, ge=1, le=30)
    lesson_date: str | None = Field(default=None, min_length=8, max_length=16)
    weekday: int | None = Field(default=None, ge=1, le=7)
    period_code: str | None = Field(default=None, min_length=1, max_length=16)
    classroom: str | None = Field(default=None, min_length=1, max_length=64)
    chapters_summary: str | None = Field(default=None, min_length=1)
    teaching_requirements: str | None = Field(default=None, min_length=1)
    credit_hours: int | None = Field(default=None, ge=1, le=8)


class CourseMetaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    academic_term: str
    course_code: str
    course_name: str
    cohort_label: str
    teacher_name: str
    syllabus_file_id: uuid.UUID | None
    timetable_file_id: uuid.UUID | None
    updated_at: datetime


class LessonScheduleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lesson_no: int
    week_no: int
    lesson_date: str
    weekday: int
    period_code: str
    classroom: str
    chapters_summary: str
    teaching_requirements: str
    credit_hours: int
    has_briefing: bool = False
    preclass_briefing: dict[str, Any] | None = None
    preview_task_id: uuid.UUID | None = None
    preview_status: str | None = None
    review_task_id: uuid.UUID | None = None
    review_status: str | None = None


class ScheduleOverviewResponse(BaseModel):
    course_meta: CourseMetaRead | None
    current_lesson_no: int | None
    next_lesson_no: int | None
    lessons: list[LessonScheduleRead]
