"""Database engine, sessions, and the per-request tenant (Row-Level Security) settings."""

import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Connection, event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, SessionTransaction

from app.core.config import get_settings

engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

_TENANT_KEY = "tenant_org_id"
_BYPASS_KEY = "bypass_rls"
_SET_TENANT_SQL = text(
    "SELECT set_config('app.current_org_id', :org_id, true), "
    "set_config('app.bypass_rls', :bypass, true)"
)


@event.listens_for(Session, "after_begin")
def _apply_tenant_settings(
    session: Session, transaction: SessionTransaction, connection: Connection
) -> None:
    """At the start of EVERY transaction, tell Postgres which organization it belongs to.

    `true` in set_config means "only for this transaction", so a pooled connection can
    never carry one company's setting over to the next request.
    """
    connection.execute(
        _SET_TENANT_SQL,
        {
            "org_id": session.info.get(_TENANT_KEY, ""),
            "bypass": "on" if session.info.get(_BYPASS_KEY) else "off",
        },
    )


async def _reapply_if_in_transaction(db: AsyncSession) -> None:
    if db.in_transaction():
        await db.execute(
            _SET_TENANT_SQL,
            {
                "org_id": db.info.get(_TENANT_KEY, ""),
                "bypass": "on" if db.info.get(_BYPASS_KEY) else "off",
            },
        )


async def set_tenant(db: AsyncSession, org_id: uuid.UUID) -> None:
    """Lock this session to ONE organization (normal requests)."""
    db.info[_TENANT_KEY] = str(org_id)
    db.info[_BYPASS_KEY] = False
    await _reapply_if_in_transaction(db)


async def enable_system_access(db: AsyncSession) -> None:
    """Allow cross-organization lookups. ONLY for auth flows (login, signup, refresh, invites)."""
    db.info[_BYPASS_KEY] = True
    await _reapply_if_in_transaction(db)


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: gives each request its own database session."""
    async with SessionLocal() as session:
        yield session


# Shortcut for endpoints: write `db: DbSession` instead of repeating Depends(get_db)
DbSession = Annotated[AsyncSession, Depends(get_db)]
