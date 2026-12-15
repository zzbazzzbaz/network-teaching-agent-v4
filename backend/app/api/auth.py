from fastapi import APIRouter

from app.api.deps import AuthServiceDep, CurrentUserDep
from app.schemas.auth import ChangePasswordRequest, LoginRequest, LoginResponse, UserRead

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login")
async def login(payload: LoginRequest, service: AuthServiceDep) -> LoginResponse:
    return await service.login(payload.username, payload.password)


@router.get("/me")
async def read_me(current_user: CurrentUserDep) -> UserRead:
    return UserRead.model_validate(current_user)


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    current_user: CurrentUserDep,
    service: AuthServiceDep,
) -> UserRead:
    updated = await service.change_password(
        current_user, payload.old_password, payload.new_password
    )
    return UserRead.model_validate(updated)
