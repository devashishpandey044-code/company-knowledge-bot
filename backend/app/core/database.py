"""Database engine and session setup."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: gives each request its own database session."""
    async with SessionLocal() as session:
        yield session


# Shortcut for endpoints: write `db: DbSession` instead of repeating Depends(get_db)
DbSession = Annotated[AsyncSession, Depends(get_db)]
