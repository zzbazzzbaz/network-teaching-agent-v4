import uuid

from fastapi import APIRouter

from app.api.deps import FileServiceDep, VerifiedUserDep
from app.schemas.files import DownloadUrlResponse, PresignUploadRequest, PresignUploadResponse

router = APIRouter(prefix="/api/files", tags=["files"])


@router.post("/presign-upload")
async def presign_upload(
    payload: PresignUploadRequest,
    user: VerifiedUserDep,
    service: FileServiceDep,
) -> PresignUploadResponse:
    return await service.create_presigned_upload(user, payload)


@router.get("/{file_id}/download-url")
async def get_download_url(
    file_id: uuid.UUID,
    user: VerifiedUserDep,
    service: FileServiceDep,
) -> DownloadUrlResponse:
    return await service.get_download_url(user, file_id)
