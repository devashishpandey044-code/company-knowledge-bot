"""Member logic: list members, change a role, remove someone from the organization."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import CurrentMember
from app.models import Membership, Role
from app.repositories.organization_repository import get_membership
from app.repositories.organization_repository import list_members as list_members_query
from app.repositories.token_repository import revoke_all_refresh_tokens_for_user
from app.repositories.user_repository import get_user_by_id
from app.schemas.invites import MemberResponse


class MemberNotFoundError(Exception):
    """No such member in the caller's organization."""


class MemberChangeNotAllowedError(Exception):
    """The change breaks a rule (for example, changing the owner or yourself)."""


async def list_members(db: AsyncSession, org_id: uuid.UUID) -> list[MemberResponse]:
    rows = await list_members_query(db, org_id)
    return [
        MemberResponse(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=membership.role.value,
            joined_at=membership.created_at,
        )
        for user, membership in rows
    ]


async def _target(db: AsyncSession, actor: CurrentMember, user_id: uuid.UUID) -> Membership:
    """The membership to change, after checking the rules every change must follow."""
    if user_id == actor.user.id:
        raise MemberChangeNotAllowedError("You can't change your own membership.")
    membership = await get_membership(db, user_id, actor.org_id)
    if membership is None:
        raise MemberNotFoundError
    if membership.role == Role.OWNER:
        raise MemberChangeNotAllowedError("The workspace owner can't be changed or removed.")
    return membership


async def change_role(
    db: AsyncSession, actor: CurrentMember, user_id: uuid.UUID, role: str
) -> MemberResponse:
    membership = await _target(db, actor, user_id)
    membership.role = Role(role)
    await db.commit()  # takes effect on their next request: roles are read from the database
    user = await get_user_by_id(db, user_id)
    assert user is not None
    return MemberResponse(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=membership.role.value,
        joined_at=membership.created_at,
    )


async def remove_member(db: AsyncSession, actor: CurrentMember, user_id: uuid.UUID) -> None:
    membership = await _target(db, actor, user_id)
    await db.delete(membership)
    await revoke_all_refresh_tokens_for_user(db, user_id)  # signs them out everywhere
    await db.commit()
