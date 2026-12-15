import uuid
from typing import Any

from fastapi import APIRouter

from app.api.deps import AnalyticsServiceDep, AuthServiceDep, TeacherUserDep
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    LessonAnalyticsDetailResponse,
    SaveBriefingRequest,
    StudentDetailResponse,
)
from app.schemas.auth import (
    ResetPasswordResponse,
    StudentBatchImportRequest,
    StudentBatchImportResult,
    StudentStatusUpdateRequest,
    UserRead,
)

router = APIRouter(tags=["analytics"])


@router.get("/api/analytics/overview")
async def get_analytics_overview(
    teacher: TeacherUserDep,
    service: AnalyticsServiceDep,
) -> AnalyticsOverviewResponse:
    return await service.get_overview()


@router.get("/api/analytics/lessons/{lesson_no}")
async def get_lesson_analytics(
    lesson_no: int,
    teacher: TeacherUserDep,
    service: AnalyticsServiceDep,
) -> LessonAnalyticsDetailResponse:
    return await service.get_lesson_detail(lesson_no)


@router.put("/api/analytics/lessons/{lesson_no}/briefing")
async def save_lesson_briefing(
    lesson_no: int,
    payload: SaveBriefingRequest,
    teacher: TeacherUserDep,
    service: AnalyticsServiceDep,
) -> dict[str, Any]:
    return await service.save_preclass_briefing(lesson_no, payload)


@router.get("/api/analytics/students/{student_id}")
async def get_student_detail(
    student_id: uuid.UUID,
    teacher: TeacherUserDep,
    service: AnalyticsServiceDep,
) -> StudentDetailResponse:
    return await service.get_student_detail(student_id)


@router.get("/api/students")
async def list_students(
    teacher: TeacherUserDep,
    service: AuthServiceDep,
) -> list[UserRead]:
    students = await service.list_students()
    return [UserRead.model_validate(s) for s in students]


@router.post("/api/students/import")
async def import_students(
    payload: StudentBatchImportRequest,
    teacher: TeacherUserDep,
    service: AuthServiceDep,
) -> StudentBatchImportResult:
    return await service.batch_import_students(payload.students)


@router.post("/api/students/{student_id}/reset-password")
async def reset_student_password(
    student_id: uuid.UUID,
    teacher: TeacherUserDep,
    service: AuthServiceDep,
) -> ResetPasswordResponse:
    return await service.reset_student_password(student_id)


@router.patch("/api/students/{student_id}/status")
async def update_student_status(
    student_id: uuid.UUID,
    payload: StudentStatusUpdateRequest,
    teacher: TeacherUserDep,
    service: AuthServiceDep,
) -> UserRead:
    updated = await service.set_student_active(student_id, payload.is_active)
    return UserRead.model_validate(updated)
