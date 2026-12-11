"""Authentication business logic."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, create_refresh_token, hash_password
from app.models import Role
from app.repositories.organization_repository import add_membership, add_organization
from app.repositories.user_repository import add_user, get_user_by_email
from app.schemas.auth import SignupRequest, TokenResponse


class EmailAlreadyRegisteredError(Exception):
    """Raised when someone signs up with an email that already exists."""


async def signup(db: AsyncSession, data: SignupRequest) -> TokenResponse:
    email = data.email.strip().lower()

    if await get_user_by_email(db, email) is not None:
        raise EmailAlreadyRegisteredError

    user = add_user(
        db, email=email, hashed_password=hash_password(data.password), full_name=data.full_name
    )
    organization = add_organization(db, name=data.organization_name)
    membership = add_membership(db, user=user, organization=organization, role=Role.OWNER)

    try:
        await db.commit()
    except IntegrityError as exc:
        # Two signups with the same email at the exact same moment
        await db.rollback()
        raise EmailAlreadyRegisteredError from exc

    return TokenResponse(
        access_token=create_access_token(user.id, organization.id, membership.role.value),
        refresh_token=create_refresh_token(user.id, organization.id),
    )
