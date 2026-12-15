from fastapi import APIRouter

from app.api.deps import ScheduleServiceDep, TeacherUserDep, VerifiedUserDep
from app.schemas.schedule import (
    ApplyScheduleRequest,
    InspectCourseFilesRequest,
    InspectCourseFilesResponse,
    LessonScheduleRead,
    LessonUpdateRequest,
    ScheduleOverviewResponse,
)

router = APIRouter(prefix="/api/schedule", tags=["schedule"])


@router.get("")
async def get_schedule(
    user: VerifiedUserDep,
    service: ScheduleServiceDep,
) -> ScheduleOverviewResponse:
    return await service.get_overview()


@router.post("/inspect-files")
async def inspect_files(
    payload: InspectCourseFilesRequest,
    teacher: TeacherUserDep,
    service: ScheduleServiceDep,
) -> InspectCourseFilesResponse:
    return await service.inspect_files(payload)


@router.post("/apply")
async def apply_schedule(
    payload: ApplyScheduleRequest,
    teacher: TeacherUserDep,
    service: ScheduleServiceDep,
) -> ScheduleOverviewResponse:
    return await service.apply_schedule(payload)


@router.put("/lessons/{lesson_no}")
async def update_lesson(
    lesson_no: int,
    payload: LessonUpdateRequest,
    teacher: TeacherUserDep,
    service: ScheduleServiceDep,
) -> LessonScheduleRead:
    return await service.update_lesson(lesson_no, payload)
