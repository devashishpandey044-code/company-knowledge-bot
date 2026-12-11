"""Integration test setup: a real, throwaway Postgres for the whole test run."""

import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from testcontainers.postgres import PostgresContainer

from app.core.config import get_settings
from app.core.database import get_db
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """Start Postgres (with pgvector) in Docker and run all migrations on it."""
    with PostgresContainer("pgvector/pgvector:pg16", driver=None) as postgres:
        url = postgres.get_connection_url().replace("postgresql://", "postgresql+asyncpg://", 1)

        # Alembic reads DATABASE_URL from the settings, so point the settings at the test DB
        os.environ["DATABASE_URL"] = url
        get_settings.cache_clear()

        alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
        alembic_config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
        command.upgrade(alembic_config, "head")

        yield url


@pytest.fixture(scope="session")
def client(database_url: str) -> Iterator[TestClient]:
    """A test client whose requests use the throwaway database."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
