"""Database queries for invitations."""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Invitation, Role


def add_invitation(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    email: str,
    role: Role,
    token_hash: str,
    invited_by: uuid.UUID,
    expires_at: datetime,
) -> Invitation:
    invitation = Invitation(
        org_id=org_id,
        email=email,
        role=role,
        token_hash=token_hash,
        invited_by=invited_by,
        expires_at=expires_at,
    )
    db.add(invitation)
    return invitation


async def get_invitation_by_token_hash(db: AsyncSession, token_hash: str) -> Invitation | None:
    result = await db.execute(select(Invitation).where(Invitation.token_hash == token_hash))
    return result.scalar_one_or_none()
