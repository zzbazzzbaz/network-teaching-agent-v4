import uuid

from app.core.config import Settings
from app.core.constants import DEFAULT_STUDENT_PASSWORD, ROLE_STUDENT
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User
from app.infra.repositories.users import UserRepository
from app.schemas.auth import (
    LoginResponse,
    ResetPasswordResponse,
    StudentBatchImportResult,
    StudentImportItem,
    UserRead,
)
from app.services.exceptions import (
    BadRequestError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)


class AuthService:
    def __init__(self, users: UserRepository, settings: Settings) -> None:
        self._users = users
        self._settings = settings

    async def login(self, username: str, password: str) -> LoginResponse:
        cleaned = username.strip()
        user = await self._users.get_by_username(cleaned)
        if user is None or not verify_password(password, user.password_hash):
            raise UnauthorizedError("账号或密码错误")
        if not user.is_active:
            raise ForbiddenError("该账号已被停用，请联系任课教师")
        token = create_access_token(user.id, user.role, self._settings)
        return LoginResponse(
            access_token=token,
            user=UserRead.model_validate(user),
        )

    async def get_user(self, user_id: uuid.UUID) -> User:
        user = await self._users.get(user_id)
        if user is None:
            raise UnauthorizedError("用户不存在或会话已失效")
        if not user.is_active:
            raise ForbiddenError("该账号已被停用")
        return user

    async def change_password(
        self,
        user: User,
        old_password: str,
        new_password: str,
    ) -> User:
        if not verify_password(old_password, user.password_hash):
            raise BadRequestError("原密码不正确")
        if old_password == new_password:
            raise BadRequestError("新密码不能与原密码相同")
        user.password_hash = hash_password(new_password)
        user.must_change_password = False
        return user

    async def list_students(self) -> list[User]:
        return await self._users.list_by_role(ROLE_STUDENT)

    async def batch_import_students(
        self,
        items: list[StudentImportItem],
    ) -> StudentBatchImportResult:
        deduped: dict[str, str] = {}
        for item in items:
            uname = item.username.strip()
            dname = item.display_name.strip()
            if uname and dname and uname not in deduped:
                deduped[uname] = dname

        existing = await self._users.list_existing_usernames(list(deduped.keys()))
        default_hash = hash_password(DEFAULT_STUDENT_PASSWORD)
        to_create: list[User] = []
        skipped: list[str] = []
        for uname, dname in deduped.items():
            if uname in existing:
                skipped.append(uname)
                continue
            to_create.append(
                User(
                    username=uname,
                    display_name=dname,
                    role=ROLE_STUDENT,
                    password_hash=default_hash,
                    must_change_password=True,
                    is_active=True,
                )
            )
        if to_create:
            await self._users.add_many(to_create)
        return StudentBatchImportResult(
            created_count=len(to_create),
            skipped_usernames=skipped,
            default_password=DEFAULT_STUDENT_PASSWORD,
        )

    async def reset_student_password(self, student_id: uuid.UUID) -> ResetPasswordResponse:
        student = await self._users.get(student_id)
        if student is None or student.role != ROLE_STUDENT:
            raise NotFoundError("学生账号不存在")
        student.password_hash = hash_password(DEFAULT_STUDENT_PASSWORD)
        student.must_change_password = True
        return ResetPasswordResponse(
            username=student.username,
            default_password=DEFAULT_STUDENT_PASSWORD,
        )

    async def set_student_active(self, student_id: uuid.UUID, is_active: bool) -> User:
        student = await self._users.get(student_id)
        if student is None or student.role != ROLE_STUDENT:
            raise NotFoundError("学生账号不存在")
        student.is_active = is_active
        return student
