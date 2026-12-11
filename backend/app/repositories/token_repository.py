"""Database queries for refresh tokens."""

import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RefreshToken


def add_refresh_token(
    db: AsyncSession,
    *,
    jti: str,
    user_id: uuid.UUID,
    org_id: uuid.UUID,
    expires_at: datetime,
) -> RefreshToken:
    token = RefreshToken(jti=jti, user_id=user_id, org_id=org_id, expires_at=expires_at)
    db.add(token)
    return token


async def get_refresh_token_by_jti(db: AsyncSession, jti: str) -> RefreshToken | None:
    result = await db.execute(select(RefreshToken).where(RefreshToken.jti == jti))
    return result.scalar_one_or_none()


async def revoke_all_refresh_tokens_for_user(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Log the user out everywhere (used when a stolen token is detected)."""
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )
