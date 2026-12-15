import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi.testclient import TestClient

from app.api.deps import (
    get_current_user,
    get_schedule_service,
)
from app.core.config import Settings
from app.db.models import Lesson, LessonTask, TaskQuestion, User
from app.infra.clients.oss_client import OssClient
from app.main import app
from app.services.exceptions import ConflictError, ExternalServiceError, NotFoundError
from app.services.task_service import TaskService


def _make_user(*, role: str = "student", must_change: bool = False) -> User:
    return User(
        id=uuid.uuid4(),
        username="202401001" if role == "student" else "teacher",
        display_name="测试用户",
        role=role,
        password_hash="hash",
        must_change_password=must_change,
        is_active=True,
        created_at=datetime.now(UTC),
    )


def test_healthz_returns_ok() -> None:
    res = TestClient(app).get("/healthz")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_domain_errors_map_to_expected_http_statuses() -> None:
    class FailingScheduleService:
        def __init__(self, exc: Exception) -> None:
            self._exc = exc

        async def get_overview(self) -> Any:
            raise self._exc

    user = _make_user(role="teacher", must_change=False)
    app.dependency_overrides[get_current_user] = lambda: user

    try:
        for exc, code in (
            (NotFoundError("missing"), 404),
            (ConflictError("dup"), 409),
            (ExternalServiceError("oss"), 502),
        ):
            app.dependency_overrides[get_schedule_service] = lambda e=exc: FailingScheduleService(e)
            res = TestClient(app).get("/api/schedule")
            assert res.status_code == code
    finally:
        app.dependency_overrides.clear()


def test_force_password_change_blocks_protected_routes() -> None:
    student = _make_user(role="student", must_change=True)
    app.dependency_overrides[get_current_user] = lambda: student
    try:
        res = TestClient(app).get("/api/tasks/student")
        assert res.status_code == 403
        assert res.json().get("code") == "PASSWORD_CHANGE_REQUIRED"
    finally:
        app.dependency_overrides.clear()


async def test_unsubmitted_student_task_strips_answers() -> None:
    lesson_id = uuid.uuid4()
    task_id = uuid.uuid4()
    lesson = Lesson(
        id=lesson_id,
        lesson_no=1,
        week_no=1,
        lesson_date="2026-09-07",
        weekday=1,
        period_code="0304",
        classroom="1-201",
        chapters_summary="第一章",
        teaching_requirements="了解体系结构",
        credit_hours=2,
    )
    task = LessonTask(
        id=task_id,
        lesson_id=lesson_id,
        kind="preview",
        status="published",
        guide_markdown="# 导读",
        published_at=datetime.now(UTC),
    )
    question = TaskQuestion(
        id=uuid.uuid4(),
        task_id=task_id,
        order_no=1,
        question_type="single_choice",
        chapter_code="01",
        knowledge_tag="OSI",
        stem="哪一层负责路由选择？",
        options=["A. 物理层", "B. 数据链路层", "C. 网络层", "D. 运输层"],
        correct_answer="C",
        explanation="网络层负责路由选择。",
    )

    class StubCourseRepo:
        async def get_lesson(self, lid: uuid.UUID) -> Lesson | None:
            return lesson if lid == lesson_id else None

    class StubTaskRepo:
        async def get_task(self, tid: uuid.UUID) -> LessonTask | None:
            return task if tid == task_id else None

        async def list_questions(self, tid: uuid.UUID) -> list[TaskQuestion]:
            return [question] if tid == task_id else []

    class StubSubRepo:
        async def get_submission(self, tid: uuid.UUID, sid: uuid.UUID) -> None:
            return None

    class StubFileRepo:
        pass

    dummy_settings = Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://u:p@127.0.0.1:5432/db",
        cors_origins=["http://localhost:5173"],
        jwt_secret_key="secret",
        llm_base_url="https://api.example.com/v1",
        llm_api_key="key",
        llm_model="m",
        llm_vision_model="v",
        oss_endpoint="https://oss-cn-beijing.aliyuncs.com",
        oss_bucket="test-bucket",
        oss_access_key_id="ak",
        oss_access_key_secret="sk",
        langfuse_base_url="https://jp.cloud.langfuse.com",
        langfuse_public_key="pk",
        langfuse_secret_key="sk",
    )
    oss = OssClient(
        dummy_settings.oss_endpoint,
        dummy_settings.oss_bucket,
        dummy_settings.oss_access_key_id,
        dummy_settings.oss_access_key_secret,
    )
    svc = TaskService(
        StubCourseRepo(),  # ty: ignore[invalid-argument-type]
        StubTaskRepo(),  # ty: ignore[invalid-argument-type]
        StubSubRepo(),  # ty: ignore[invalid-argument-type]
        StubFileRepo(),  # ty: ignore[invalid-argument-type]
        oss,
    )
    student = _make_user(role="student", must_change=False)
    detail = await svc.get_student_task_detail(student, task_id)
    dumped = detail.model_dump(mode="json")
    q_dict = dumped["questions"][0]
    assert "correct_answer" not in q_dict
    assert "explanation" not in q_dict
    assert "rubric" not in q_dict
