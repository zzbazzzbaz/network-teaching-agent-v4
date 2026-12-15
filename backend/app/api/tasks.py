import uuid

from fastapi import APIRouter, status

from app.api.deps import TaskServiceDep, TeacherUserDep, VerifiedUserDep
from app.schemas.tasks import (
    LessonTasksBundle,
    PublishTaskRequest,
    StudentHomeTimelineResponse,
    StudentTaskDetail,
    SubmitTaskRequest,
    TeacherTaskDetail,
    TeacherTaskUpdateRequest,
)

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("/teacher/lessons/{lesson_no}")
async def get_teacher_lesson_tasks(
    lesson_no: int,
    teacher: TeacherUserDep,
    service: TaskServiceDep,
) -> LessonTasksBundle:
    return await service.get_teacher_lesson_tasks(lesson_no)


@router.put("/teacher/lessons/{lesson_no}/{kind}")
async def upsert_teacher_task(
    lesson_no: int,
    kind: str,
    payload: TeacherTaskUpdateRequest,
    teacher: TeacherUserDep,
    service: TaskServiceDep,
) -> TeacherTaskDetail:
    return await service.upsert_teacher_task(lesson_no, kind, payload)


@router.post("/teacher/lessons/{lesson_no}/{kind}/publish")
async def publish_teacher_task(
    lesson_no: int,
    kind: str,
    payload: PublishTaskRequest,
    teacher: TeacherUserDep,
    service: TaskServiceDep,
) -> TeacherTaskDetail:
    return await service.set_publish_status(lesson_no, kind, payload)


@router.delete("/teacher/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_teacher_question(
    question_id: uuid.UUID,
    teacher: TeacherUserDep,
    service: TaskServiceDep,
) -> None:
    await service.delete_question(question_id)


@router.get("/student")
async def list_student_tasks(
    user: VerifiedUserDep,
    service: TaskServiceDep,
) -> StudentHomeTimelineResponse:
    return await service.list_student_timeline(user)


@router.get("/student/{task_id}")
async def get_student_task(
    task_id: uuid.UUID,
    user: VerifiedUserDep,
    service: TaskServiceDep,
) -> StudentTaskDetail:
    return await service.get_student_task_detail(user, task_id)


@router.post("/student/{task_id}/submit")
async def submit_student_task(
    task_id: uuid.UUID,
    payload: SubmitTaskRequest,
    user: VerifiedUserDep,
    service: TaskServiceDep,
) -> StudentTaskDetail:
    return await service.submit_student_task(user, task_id, payload)
