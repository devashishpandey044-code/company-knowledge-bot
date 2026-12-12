"""Test doubles: simple in-memory replacements for outside services."""

import hashlib
import math
import re
import uuid
from collections.abc import AsyncIterator

from app.graph.nodes.grade import GRADE_PROMPT
from app.graph.nodes.rewrite import REWRITE_PROMPT
from app.llm.prompting import load_prompt
from app.llm_gateway.client import LLMError
from app.models.chunk import EMBEDDING_DIM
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


class FakeEmbedder:
    """A tiny stand-in for the real model: texts that share words get similar vectors.

    Each word is hashed to one of the 384 positions, so it's instant and needs no download,
    yet "casual leaves" still lands closest to a chunk containing "casual leaves".
    """

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIM
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            position = int(hashlib.sha256(word.encode()).hexdigest(), 16) % EMBEDDING_DIM
            vector[position] += 1.0
        length = math.sqrt(sum(value * value for value in vector))
        if length == 0:
            vector[0] = 1.0  # never return all zeros (cosine distance needs a direction)
            return vector
        return [value / length for value in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


class FakeChatLLM:
    """Records every prompt and plays each role of the real model with fixed replies.

    - rewrite step: returns `rewrite_answer`, or the latest question unchanged
    - grade step:   returns `grade_answer`, or says every source helps
    - answer step:  returns `answer` (streamed word by word by stream())
    Set `fail = True` to simulate the model being down.
    """

    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []
        self.answer = "According to the documents, the answer is in the first source [1]."
        self.rewrite_answer: str | None = None
        self.grade_answer: str | None = None
        self.fail = False

    def calls_for(self, prompt_name: str) -> list[list[dict[str, str]]]:
        """Only the calls made with one prompt, e.g. calls_for("grade_v1")."""
        system = load_prompt(prompt_name)
        return [call for call in self.calls if call[0]["content"] == system]

    async def complete(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        if self.fail:
            raise LLMError("Simulated outage")
        system, user = messages[0]["content"], messages[-1]["content"]
        if system == load_prompt(REWRITE_PROMPT):
            return self.rewrite_answer or user.rsplit("Latest question: ", 1)[-1]
        if system == load_prompt(GRADE_PROMPT):
            if self.grade_answer is not None:
                return self.grade_answer
            source_count = user.count("<source id=")
            return "".join(f"[{number}]" for number in range(1, source_count + 1))
        return self.answer

    async def stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        """Sends the answer word by word, like a real model typing."""
        self.calls.append(messages)
        if self.fail:
            raise LLMError("Simulated outage")
        for piece in re.findall(r"\S+\s*", self.answer):
            yield piece
