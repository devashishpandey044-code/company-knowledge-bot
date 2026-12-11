"""Database queries for organizations and memberships."""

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
