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
