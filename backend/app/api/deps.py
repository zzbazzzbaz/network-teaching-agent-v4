import uuid
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.constants import ROLE_TEACHER
from app.core.logging import user_id_var
from app.core.security import decode_access_token
from app.db.models import User
from app.db.session import SessionFactory, get_session
from app.infra.clients.oss_client import OssClient
from app.infra.repositories.conversations import ConversationRepository
from app.infra.repositories.course import CourseRepository
from app.infra.repositories.files import FileRepository
from app.infra.repositories.submissions import SubmissionRepository
from app.infra.repositories.tasks import TaskRepository
from app.infra.repositories.users import UserRepository
from app.infra.unit_of_work import UnitOfWork
from app.services.analytics_service import AnalyticsService
from app.services.auth_service import AuthService
from app.services.chat_service import ChatService
from app.services.exceptions import (
    ForbiddenError,
    PasswordChangeRequiredError,
    UnauthorizedError,
)
from app.services.file_service import FileService
from app.services.grading_service import GradingService
from app.services.mistake_service import MistakeService
from app.services.schedule_service import ScheduleService
from app.services.task_service import TaskService
from app.services.textbook_service import TextbookService

_bearer = HTTPBearer(auto_error=False)


@lru_cache
def get_oss_client() -> OssClient:
    s = get_settings()
    return OssClient(
        endpoint=s.oss_endpoint,
        bucket=s.oss_bucket,
        access_key_id=s.oss_access_key_id,
        access_key_secret=s.oss_access_key_secret,
    )


@lru_cache
def get_textbook_service() -> TextbookService:
    return TextbookService()


@lru_cache
def get_unit_of_work() -> UnitOfWork:
    return UnitOfWork(SessionFactory)


@lru_cache
def get_chat_service() -> ChatService:
    return ChatService(
        settings=get_settings(),
        uow=get_unit_of_work(),
        oss=get_oss_client(),
        textbook=get_textbook_service(),
    )


SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
OssClientDep = Annotated[OssClient, Depends(get_oss_client)]
ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]


def get_auth_service(session: SessionDep, settings: SettingsDep) -> AuthService:
    return AuthService(UserRepository(session), settings)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_file_service(session: SessionDep, oss: OssClientDep) -> FileService:
    return FileService(FileRepository(session), oss)


FileServiceDep = Annotated[FileService, Depends(get_file_service)]


def get_schedule_service(session: SessionDep, oss: OssClientDep) -> ScheduleService:
    return ScheduleService(
        CourseRepository(session),
        TaskRepository(session),
        FileRepository(session),
        oss,
    )


ScheduleServiceDep = Annotated[ScheduleService, Depends(get_schedule_service)]


def get_task_service(
    session: SessionDep,
    settings: SettingsDep,
    oss: OssClientDep,
) -> TaskService:
    files_repo = FileRepository(session)
    grading = GradingService(settings, files_repo, oss)
    return TaskService(
        CourseRepository(session),
        TaskRepository(session),
        SubmissionRepository(session),
        files_repo,
        oss,
        grading=grading,
    )


TaskServiceDep = Annotated[TaskService, Depends(get_task_service)]


def get_mistake_service(session: SessionDep, oss: OssClientDep) -> MistakeService:
    return MistakeService(
        SubmissionRepository(session),
        ConversationRepository(session),
        FileRepository(session),
        oss,
    )


MistakeServiceDep = Annotated[MistakeService, Depends(get_mistake_service)]


def get_analytics_service(session: SessionDep) -> AnalyticsService:
    return AnalyticsService(
        UserRepository(session),
        CourseRepository(session),
        TaskRepository(session),
        SubmissionRepository(session),
        ConversationRepository(session),
    )


AnalyticsServiceDep = Annotated[AnalyticsService, Depends(get_analytics_service)]


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: SettingsDep,
    auth: AuthServiceDep,
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("请先登录")
    try:
        payload = decode_access_token(credentials.credentials, settings)
        user_id = uuid.UUID(str(payload.get("sub")))
    except (jwt.PyJWTError, ValueError) as err:
        raise UnauthorizedError("登录凭证无效或已过期") from err
    user = await auth.get_user(user_id)
    user_id_var.set(str(user.id))
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


async def get_verified_user(user: CurrentUserDep) -> User:
    if user.must_change_password:
        raise PasswordChangeRequiredError("首次登录请先修改初始密码")
    return user


VerifiedUserDep = Annotated[User, Depends(get_verified_user)]


async def get_teacher_user(user: VerifiedUserDep) -> User:
    if user.role != ROLE_TEACHER:
        raise ForbiddenError("仅任课教师可执行此操作")
    return user


TeacherUserDep = Annotated[User, Depends(get_teacher_user)]
