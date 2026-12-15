import uuid
from pathlib import Path

from app.core.constants import (
    ALLOWED_IMAGE_EXTENSIONS,
    IMAGE_MIME_BY_EXT,
    MAX_UPLOAD_DOC_BYTES,
    MAX_UPLOAD_IMAGE_BYTES,
    PURPOSE_ANSWER_IMAGE,
    PURPOSE_CHAT_IMAGE,
    PURPOSE_SYLLABUS,
    PURPOSE_TIMETABLE,
    ROLE_TEACHER,
    VALID_UPLOAD_PURPOSES,
)
from app.db.models import UploadedFile, User
from app.infra.clients.oss_client import OssClient
from app.infra.repositories.files import FileRepository
from app.schemas.files import DownloadUrlResponse, PresignUploadRequest, PresignUploadResponse
from app.services.exceptions import (
    BadRequestError,
    ExternalServiceError,
    ForbiddenError,
    NotFoundError,
)

_DOC_MIME_BY_EXT = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class FileService:
    def __init__(self, files: FileRepository, oss: OssClient) -> None:
        self._files = files
        self._oss = oss

    @staticmethod
    def _validate_upload(user: User, payload: PresignUploadRequest) -> tuple[str, str]:
        if payload.purpose not in VALID_UPLOAD_PURPOSES:
            raise BadRequestError(f"不支持的上传用途: {payload.purpose}")

        ext = Path(payload.filename).suffix.lower()
        if payload.purpose == PURPOSE_SYLLABUS:
            if user.role != ROLE_TEACHER:
                raise ForbiddenError("仅教师可上传授课计划")
            if ext == ".doc":
                raise BadRequestError("仅支持标准 .docx 授课计划，请先在 Word/WPS 中另存为 .docx")
            if ext != ".docx":
                raise BadRequestError("授课计划仅支持 .docx 格式")
            if payload.size_bytes > MAX_UPLOAD_DOC_BYTES:
                raise BadRequestError("授课计划文件过大")
            return ext, _DOC_MIME_BY_EXT[".docx"]

        if payload.purpose == PURPOSE_TIMETABLE:
            if user.role != ROLE_TEACHER:
                raise ForbiddenError("仅教师可上传课表")
            if ext != ".xlsx":
                raise BadRequestError("课表仅支持 .xlsx 格式")
            if payload.size_bytes > MAX_UPLOAD_DOC_BYTES:
                raise BadRequestError("课表文件过大")
            return ext, _DOC_MIME_BY_EXT[".xlsx"]

        if payload.purpose in {PURPOSE_ANSWER_IMAGE, PURPOSE_CHAT_IMAGE}:
            if ext not in ALLOWED_IMAGE_EXTENSIONS:
                raise BadRequestError("图片仅支持 jpg、jpeg、png、webp 格式")
            if payload.size_bytes > MAX_UPLOAD_IMAGE_BYTES:
                raise BadRequestError("图片大小不能超过 10MB")
            return ext, IMAGE_MIME_BY_EXT[ext]

        raise BadRequestError("未知上传类型")

    async def create_presigned_upload(
        self,
        user: User,
        payload: PresignUploadRequest,
    ) -> PresignUploadResponse:
        ext, mime_type = self._validate_upload(user, payload)
        file_id = uuid.uuid4()
        oss_key = self._oss.build_object_key(payload.purpose, user.id, file_id, ext)
        try:
            upload_url = await self._oss.presign_put(oss_key, content_type=mime_type)
        except Exception as err:
            raise ExternalServiceError("生成 OSS 上传链接失败") from err

        record = UploadedFile(
            id=file_id,
            uploader_id=user.id,
            purpose=payload.purpose,
            original_name=Path(payload.filename).name[:255],
            mime_type=mime_type,
            size_bytes=payload.size_bytes,
            oss_key=oss_key,
        )
        await self._files.add(record)
        return PresignUploadResponse(
            file_id=file_id,
            upload_url=upload_url,
            oss_key=oss_key,
            required_headers={"Content-Type": mime_type},
        )

    async def get_download_url(
        self,
        user: User,
        file_id: uuid.UUID,
    ) -> DownloadUrlResponse:
        record = await self._files.get(file_id)
        if record is None:
            raise NotFoundError("文件不存在")
        if user.role != ROLE_TEACHER and record.uploader_id != user.id:
            raise ForbiddenError("无权访问该文件")
        try:
            url = await self._oss.presign_get(record.oss_key)
        except Exception as err:
            raise ExternalServiceError("生成 OSS 下载链接失败") from err
        return DownloadUrlResponse(
            file_id=record.id,
            original_name=record.original_name,
            mime_type=record.mime_type,
            download_url=url,
        )
