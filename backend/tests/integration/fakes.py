"""Test doubles: simple in-memory replacements for outside services."""


class InMemoryFileStore:
    """Behaves like the real file storage, but keeps files in a dictionary."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    async def save(self, key: str, data: bytes, content_type: str) -> None:
        self.files[key] = data

    async def delete(self, key: str) -> None:
        self.files.pop(key, None)
