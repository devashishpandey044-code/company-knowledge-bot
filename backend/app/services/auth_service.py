"""Authentication business logic: signup, login, refresh, logout."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import enable_system_access
from app.core.security import (
    InvalidTokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import Role
from app.repositories.organization_repository import (
    add_membership,
    add_organization,
    get_first_membership_for_user,
    get_membership,
)
from app.repositories.token_repository import (
    add_refresh_token,
    get_refresh_token_by_jti,
    revoke_all_refresh_tokens_for_user,
)
from app.repositories.user_repository import add_user, get_user_by_email, get_user_by_id
from app.schemas.auth import LoginRequest, SignupRequest, TokenResponse


class EmailAlreadyRegisteredError(Exception):
    """Someone signed up with an email that already exists."""


class InvalidCredentialsError(Exception):
    """Wrong email or password (we never say which one)."""


class InvalidRefreshTokenError(Exception):
    """The refresh token is expired, revoked, fake or unknown."""


# Used when the email doesn't exist, so a failed login takes the same time either way.
# Otherwise attackers could measure response times to find out which emails are registered.
_DUMMY_HASH = hash_password("dummy-password-used-only-for-timing")


def issue_tokens(
    db: AsyncSession, *, user_id: uuid.UUID, org_id: uuid.UUID, role: Role
) -> TokenResponse:
    """Create a new access + refresh token pair and remember the refresh token."""
    access_token = create_access_token(user_id, org_id, role.value)
    refresh_token, jti, expires_at = create_refresh_token(user_id, org_id)
    add_refresh_token(db, jti=jti, user_id=user_id, org_id=org_id, expires_at=expires_at)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


async def signup(db: AsyncSession, data: SignupRequest) -> TokenResponse:
    await enable_system_access(db)  # the new organization doesn't exist yet
    email = data.email.strip().lower()

    if await get_user_by_email(db, email) is not None:
        raise EmailAlreadyRegisteredError

    user = add_user(
        db, email=email, hashed_password=hash_password(data.password), full_name=data.full_name
    )
    organization = add_organization(db, name=data.organization_name)
    add_membership(db, user=user, organization=organization, role=Role.OWNER)

    try:
        await db.flush()  # sends the new rows to Postgres so user.id and organization.id exist
        tokens = issue_tokens(db, user_id=user.id, org_id=organization.id, role=Role.OWNER)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise EmailAlreadyRegisteredError from exc
    return tokens


async def login(db: AsyncSession, data: LoginRequest) -> TokenResponse:
    await enable_system_access(db)  # we don't know the user's organization yet
    email = data.email.strip().lower()
    user = await get_user_by_email(db, email)

    if user is None:
        verify_password(data.password, _DUMMY_HASH)  # same work as a real check
        raise InvalidCredentialsError
    if not verify_password(data.password, user.hashed_password) or not user.is_active:
        raise InvalidCredentialsError

    membership = await get_first_membership_for_user(db, user.id)
    if membership is None:
        raise InvalidCredentialsError

    tokens = issue_tokens(db, user_id=user.id, org_id=membership.org_id, role=membership.role)
    await db.commit()
    return tokens


async def refresh(db: AsyncSession, refresh_token: str) -> TokenResponse:
    await enable_system_access(db)  # look the token up before trusting its organization
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except InvalidTokenError as exc:
        raise InvalidRefreshTokenError from exc

    stored = await get_refresh_token_by_jti(db, str(payload["jti"]))
    if stored is None:
        raise InvalidRefreshTokenError

    if stored.revoked_at is not None:
        # A cancelled token was used again: it was probably stolen. Log out everywhere.
        await revoke_all_refresh_tokens_for_user(db, stored.user_id)
        await db.commit()
        raise InvalidRefreshTokenError

    user = await get_user_by_id(db, stored.user_id)
    membership = await get_membership(db, stored.user_id, stored.org_id)
    if user is None or not user.is_active or membership is None:
        raise InvalidRefreshTokenError

    stored.revoked_at = datetime.now(UTC)  # rotation: the old refresh token stops working
    tokens = issue_tokens(db, user_id=user.id, org_id=membership.org_id, role=membership.role)
    await db.commit()
    return tokens


async def logout(db: AsyncSession, refresh_token: str) -> None:
    await enable_system_access(db)
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except InvalidTokenError:
        return  # already invalid: nothing to cancel

    stored = await get_refresh_token_by_jti(db, str(payload["jti"]))
    if stored is not None and stored.revoked_at is None:
        stored.revoked_at = datetime.now(UTC)
        await db.commit()
