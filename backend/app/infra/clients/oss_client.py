import asyncio
import uuid

import oss2

from app.core.constants import APP_OSS_PREFIX, OSS_PRESIGN_EXPIRES_SECONDS


class OssClient:
    def __init__(
        self,
        endpoint: str,
        bucket: str,
        access_key_id: str,
        access_key_secret: str,
    ) -> None:
        auth = oss2.Auth(access_key_id, access_key_secret)
        self._bucket = oss2.Bucket(auth, endpoint, bucket)
        self._prefix = APP_OSS_PREFIX

    def build_object_key(
        self,
        purpose: str,
        user_id: uuid.UUID,
        file_id: uuid.UUID,
        ext: str,
    ) -> str:
        clean_ext = ext if ext.startswith(".") else f".{ext}"
        return f"{self._prefix}/{purpose}/{user_id}/{file_id}{clean_ext.lower()}"

    async def presign_put(
        self,
        key: str,
        content_type: str | None = None,
        expires: int = OSS_PRESIGN_EXPIRES_SECONDS,
    ) -> str:
        headers = {"Content-Type": content_type} if content_type else None
        return await asyncio.to_thread(
            self._bucket.sign_url,
            "PUT",
            key,
            expires,
            headers=headers,
            slash_safe=True,
        )

    async def presign_get(self, key: str, expires: int = OSS_PRESIGN_EXPIRES_SECONDS) -> str:
        return await asyncio.to_thread(
            self._bucket.sign_url,
            "GET",
            key,
            expires,
            slash_safe=True,
        )

    async def put_bytes(self, key: str, data: bytes, content_type: str | None = None) -> None:
        headers = {"Content-Type": content_type} if content_type else None
        await asyncio.to_thread(self._bucket.put_object, key, data, headers=headers)

    async def get_bytes(self, key: str) -> bytes:
        def _read() -> bytes:
            result = self._bucket.get_object(key)
            return result.read()

        return await asyncio.to_thread(_read)

    async def exists(self, key: str) -> bool:
        def _check() -> bool:
            try:
                meta = self._bucket.head_object(key)
                return (meta.content_length or 0) > 0
            except oss2.exceptions.NoSuchKey:
                return False
            except oss2.exceptions.NotFound:
                return False

        return await asyncio.to_thread(_check)
