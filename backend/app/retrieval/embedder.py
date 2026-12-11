"""Embeddings: turn text into vectors (lists of numbers) that capture its meaning."""

import threading
from typing import Annotated, Any, Protocol

from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings
from app.models.chunk import EMBEDDING_DIM


class Embedder(Protocol):
    """Anything that can turn text into vectors. Tests swap in a fake one."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class FastEmbedEmbedder:
    """Runs the BGE model locally with ONNX Runtime: no PyTorch, no API key, no cost."""

    def __init__(self, settings: Settings) -> None:
        self._model_name = settings.embedding_model
        self._cache_dir = settings.embedding_cache_dir
        self._model: Any = None
        self._lock = threading.Lock()

    def _get_model(self) -> Any:
        # Load the model on first use only: it takes a few seconds (and downloads ~70 MB once)
        with self._lock:
            if self._model is None:
                from fastembed import TextEmbedding

                self._model = TextEmbedding(model_name=self._model_name, cache_dir=self._cache_dir)
            return self._model

    @staticmethod
    def _to_list(vector: Any) -> list[float]:
        values: list[float] = vector.tolist()
        if len(values) != EMBEDDING_DIM:
            raise ValueError(f"Expected {EMBEDDING_DIM} numbers per vector, got {len(values)}")
        return values

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed document chunks ("passages")."""
        return [self._to_list(vector) for vector in self._get_model().passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        """Embed a user's question."""
        return self._to_list(next(iter(self._get_model().query_embed(text))))


def get_embedder(request: Request) -> Embedder:
    embedder: Embedder | None = getattr(request.app.state, "embedder", None)
    if embedder is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Search is not set up"
        )
    return embedder


EmbedderDep = Annotated[Embedder, Depends(get_embedder)]
