"""Entry point: builds the FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.asyncio import Redis

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.llm_gateway.client import LiteLLMChat
from app.retrieval.embedder import FastEmbedEmbedder
from app.storage.file_store import S3FileStore
from app.workers.queue import CeleryDocumentQueue, InlineDocumentQueue


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup: create shared clients. Shutdown: close them."""
    settings = get_settings()
    problems = settings.production_problems()
    if problems:
        # Refuse to start with unsafe settings, instead of running insecurely
        raise RuntimeError("Unsafe production settings: " + "; ".join(problems))

    app.state.redis = Redis.from_url(settings.redis_url, decode_responses=True)
    app.state.file_store = S3FileStore(settings)  # no network call until the first upload
    app.state.embedder = FastEmbedEmbedder(settings)  # the model loads on the first search
    app.state.llm = LiteLLMChat(settings)  # LiteLLM loads on the first question
    if settings.document_queue == "inline":
        app.state.document_queue = InlineDocumentQueue(
            SessionLocal, app.state.file_store, app.state.embedder
        )
    else:
        app.state.document_queue = CeleryDocumentQueue()
    try:
        yield
    finally:
        if isinstance(app.state.document_queue, InlineDocumentQueue):
            await app.state.document_queue.aclose()
        await app.state.redis.aclose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
