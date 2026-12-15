import uuid

from pydantic import BaseModel, Field


class PresignUploadRequest(BaseModel):
    purpose: str = Field(min_length=1, max_length=32)
    filename: str = Field(min_length=1, max_length=255)
    size_bytes: int = Field(gt=0)
    content_type: str | None = Field(default=None, max_length=120)


class PresignUploadResponse(BaseModel):
    file_id: uuid.UUID
    upload_url: str
    oss_key: str
    method: str = "PUT"
    required_headers: dict[str, str]


class DownloadUrlResponse(BaseModel):
    file_id: uuid.UUID
    original_name: str
    mime_type: str
    download_url: str
