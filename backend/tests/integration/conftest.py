"""Integration test setup: a real, throwaway Postgres and Redis for the whole test run."""

import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer

from app.core.config import get_settings
from app.core.database import get_db
from app.llm_gateway.client import get_llm
from app.main import app
from app.retrieval.embedder import get_embedder
from app.storage.file_store import get_file_store
from app.workers.queue import get_document_queue
from tests.integration.fakes import (
    FakeChatLLM,
    FakeDocumentQueue,
    FakeEmbedder,
    InMemoryFileStore,
)

BACKEND_DIR = Path(__file__).resolve().parents[2]
APP_DB_PASSWORD = "kb_app_test_password"


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """Start Postgres, run migrations as the owner, and return the kb_app (RLS) URL."""
    with PostgresContainer("pgvector/pgvector:pg16", driver=None) as postgres:
        owner_url = postgres.get_connection_url().replace(
            "postgresql://", "postgresql+asyncpg://", 1
        )

        # Migrations run as the owner and create the kb_app user with this password
        os.environ["MIGRATIONS_DATABASE_URL"] = owner_url
        os.environ["APP_DB_PASSWORD"] = APP_DB_PASSWORD
        get_settings.cache_clear()

        alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
        alembic_config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
        command.upgrade(alembic_config, "head")

        # The app (and the tests) connect as kb_app, exactly like in real use
        app_url = (
            make_url(owner_url)
            .set(username="kb_app", password=APP_DB_PASSWORD)
            .render_as_string(hide_password=False)
        )
        os.environ["DATABASE_URL"] = app_url
        get_settings.cache_clear()

        yield app_url


@pytest.fixture(scope="session")
def redis_url() -> Iterator[str]:
    """Start a throwaway Redis for the rate limiter."""
    with RedisContainer("redis:7-alpine") as redis_container:
        host = redis_container.get_container_host_ip()
        port = redis_container.get_exposed_port(6379)
        url = f"redis://{host}:{port}/0"
        os.environ["REDIS_URL"] = url
        get_settings.cache_clear()
        yield url


@pytest.fixture(scope="session")
def file_store() -> InMemoryFileStore:
    """Fake file storage, so tests don't need RustFS."""
    return InMemoryFileStore()


@pytest.fixture(scope="session")
def document_queue() -> FakeDocumentQueue:
    """Fake job queue, so tests don't need a running Celery worker."""
    return FakeDocumentQueue()


@pytest.fixture(scope="session")
def embedder() -> FakeEmbedder:
    """Fake embedding model, so tests never download the real one."""
    return FakeEmbedder()


@pytest.fixture(scope="session")
def llm() -> FakeChatLLM:
    """Fake LLM, so tests never call a real (paid, slow, unpredictable) model."""
    return FakeChatLLM()


@pytest.fixture(scope="session")
def client(
    database_url: str,
    redis_url: str,
    file_store: InMemoryFileStore,
    document_queue: FakeDocumentQueue,
    embedder: FakeEmbedder,
    llm: FakeChatLLM,
) -> Iterator[TestClient]:
    """A test client using throwaway Postgres/Redis and fake storage, queue, model and LLM."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_file_store] = lambda: file_store
    app.dependency_overrides[get_document_queue] = lambda: document_queue
    app.dependency_overrides[get_embedder] = lambda: embedder
    app.dependency_overrides[get_llm] = lambda: llm
    with TestClient(app) as test_client:  # "with" runs the lifespan, which connects to Redis
        yield test_client
    app.dependency_overrides.clear()
