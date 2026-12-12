"""Database queries for organizations and memberships."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Membership, Organization, Role, User


def add_organization(db: AsyncSession, *, name: str) -> Organization:
    organization = Organization(name=name)
    db.add(organization)
    return organization


def add_membership(
    db: AsyncSession, *, user: User, organization: Organization, role: Role
) -> Membership:
    membership = Membership(user=user, organization=organization, role=role)
    db.add(membership)
    return membership


def add_membership_to_org(
    db: AsyncSession, *, user: User, org_id: uuid.UUID, role: Role
) -> Membership:
    """Add a user to an existing organization by its ID (used when accepting an invite)."""
    membership = Membership(user=user, org_id=org_id, role=role)
    db.add(membership)
    return membership


async def get_membership(
    db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID
) -> Membership | None:
    """The user's membership in ONE specific organization (or None)."""
    result = await db.execute(
        select(Membership).where(Membership.user_id == user_id, Membership.org_id == org_id)
    )
    return result.scalar_one_or_none()


async def get_first_membership_for_user(db: AsyncSession, user_id: uuid.UUID) -> Membership | None:
    """The user's oldest membership: the organization they log in to by default."""
    result = await db.execute(
        select(Membership)
        .where(Membership.user_id == user_id)
        .order_by(Membership.created_at)
        .limit(1)
    )
    return result.scalar_one_or_none()


async def list_members(db: AsyncSession, org_id: uuid.UUID) -> list[tuple[User, Membership]]:
    """Everyone in ONE organization. The org_id filter is what keeps companies separate."""
    result = await db.execute(
        select(User, Membership)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.org_id == org_id)
        .order_by(Membership.created_at)
    )
    return [(user, membership) for user, membership in result.all()]


async def get_organization(db: AsyncSession, org_id: uuid.UUID) -> Organization | None:
    return await db.get(Organization, org_id)
