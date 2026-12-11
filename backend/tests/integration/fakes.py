"""Test doubles: simple in-memory replacements for outside services."""

import uuid

from app.storage.file_store import StorageError


class InMemoryFileStore:
    """Behaves like the real file storage, but keeps files in a dictionary."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    async def save(self, key: str, data: bytes, content_type: str) -> None:
        self.files[key] = data

    async def load(self, key: str) -> bytes:
        if key not in self.files:
            raise StorageError(f"No such file: {key}")
        return self.files[key]

    async def delete(self, key: str) -> None:
        self.files.pop(key, None)


class FakeDocumentQueue:
    """Records jobs instead of sending them to Celery."""

    def __init__(self) -> None:
        self.jobs: list[tuple[str, str]] = []

    async def enqueue(self, document_id: uuid.UUID, org_id: uuid.UUID) -> bool:
        self.jobs.append((str(document_id), str(org_id)))
        return True
