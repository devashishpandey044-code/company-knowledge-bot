"""Member logic."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.organization_repository import list_members as list_members_query
from app.schemas.invites import MemberResponse


async def list_members(db: AsyncSession, org_id: uuid.UUID) -> list[MemberResponse]:
    rows = await list_members_query(db, org_id)
    return [
        MemberResponse(
            user_id=user.id, email=user.email, full_name=user.full_name, role=membership.role.value
        )
        for user, membership in rows
    ]
