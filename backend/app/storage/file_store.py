"""File storage: where original uploaded files live.

S3-compatible: RustFS locally, AWS S3 (or similar) in production. Tests use an in-memory fake.
"""

import asyncio
import logging
from typing import Annotated, Any, Protocol

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings

logger = logging.getLogger(__name__)


class StorageError(Exception):
    """File storage is unreachable, refused the operation, or the file is missing."""


class FileStore(Protocol):
    """What any file storage must be able to do. The app only depends on this."""

    async def save(self, key: str, data: bytes, content_type: str) -> None: ...

    async def load(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...


class S3FileStore:
    """FileStore backed by any S3-compatible service."""

    def __init__(self, settings: Settings) -> None:
        self._bucket = settings.s3_bucket
        self._region = settings.s3_region
        self._client: Any = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
            config=Config(
                s3={"addressing_style": "path"},  # bucket in the URL path, as RustFS expects
                connect_timeout=3,
                read_timeout=30,
                retries={"max_attempts": 2},
                # Only send checksums when S3 requires them: some S3-compatible services
                # (Backblaze B2, older RustFS/MinIO) reject the newer checksum headers
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    def _put(self, key: str, data: bytes, content_type: str) -> None:
        try:
            self._client.put_object(
                Bucket=self._bucket, Key=key, Body=data, ContentType=content_type
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "NoSuchBucket":
                raise
            # Very first upload: create the bucket, then try again
            self._create_bucket()
            self._client.put_object(
                Bucket=self._bucket, Key=key, Body=data, ContentType=content_type
            )

    def _create_bucket(self) -> None:
        if self._region == "us-east-1":
            self._client.create_bucket(Bucket=self._bucket)
        else:  # every other region must be named when creating a bucket
            self._client.create_bucket(
                Bucket=self._bucket,
                CreateBucketConfiguration={"LocationConstraint": self._region},
            )

    def _get(self, key: str) -> bytes:
        response = self._client.get_object(Bucket=self._bucket, Key=key)
        data: bytes = response["Body"].read()
        return data

    async def save(self, key: str, data: bytes, content_type: str) -> None:
        try:
            # boto3 is blocking, so run it in a thread to keep the app responsive
            await asyncio.to_thread(self._put, key, data, content_type)
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Could not save a file to storage")
            raise StorageError(str(exc)) from exc

    async def load(self, key: str) -> bytes:
        try:
            return await asyncio.to_thread(self._get, key)
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(str(exc)) from exc

    async def delete(self, key: str) -> None:
        try:
            await asyncio.to_thread(self._client.delete_object, Bucket=self._bucket, Key=key)
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(str(exc)) from exc


def get_file_store(request: Request) -> FileStore:
    """FastAPI dependency: the storage created at startup (tests swap in a fake)."""
    store: FileStore | None = getattr(request.app.state, "file_store", None)
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="File storage is not set up"
        )
    return store


FileStoreDep = Annotated[FileStore, Depends(get_file_store)]
