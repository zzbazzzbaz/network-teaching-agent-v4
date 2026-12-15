import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    display_name: str
    role: str
    must_change_password: bool
    is_active: bool
    created_at: datetime


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)


class StudentImportItem(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=100)


class StudentBatchImportRequest(BaseModel):
    students: list[StudentImportItem] = Field(min_length=1, max_length=500)


class StudentBatchImportResult(BaseModel):
    created_count: int
    skipped_usernames: list[str]
    default_password: str


class StudentStatusUpdateRequest(BaseModel):
    is_active: bool


class ResetPasswordResponse(BaseModel):
    username: str
    default_password: str
