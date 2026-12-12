"""Invite logic: create, list, preview, revoke and accept invites."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import enable_system_access
from app.core.invite_tokens import generate_invite_token, hash_token
from app.core.security import hash_password
from app.models import Invitation, Role
from app.repositories.invitation_repository import (
    add_invitation,
    get_invitation,
    get_invitation_by_token_hash,
    list_pending_invitations,
)
from app.repositories.organization_repository import add_membership_to_org, get_organization
from app.repositories.user_repository import add_user, get_user_by_email
from app.schemas.auth import TokenResponse
from app.schemas.invites import (
    InviteAcceptRequest,
    InviteCreateRequest,
    InvitePreviewResponse,
    InviteResponse,
    PendingInviteResponse,
)
from app.services.auth_service import EmailAlreadyRegisteredError, issue_tokens


class InvalidInviteError(Exception):
    """The invite token is unknown, already used, revoked or expired."""


class InviteNotFoundError(Exception):
    """No pending invite with this id in the caller's organization."""


async def create_invite(
    db: AsyncSession, *, org_id: uuid.UUID, invited_by: uuid.UUID, data: InviteCreateRequest
) -> InviteResponse:
    token, token_hash = generate_invite_token()
    expires_at = datetime.now(UTC) + timedelta(days=get_settings().invite_days)

    invitation = add_invitation(
        db,
        org_id=org_id,  # always the INVITER's organization, taken from their token
        email=data.email.strip().lower(),
        role=Role(data.role),
        token_hash=token_hash,
        invited_by=invited_by,
        expires_at=expires_at,
    )
    await db.commit()

    return InviteResponse(
        invite_id=invitation.id,
        email=invitation.email,
        role=invitation.role.value,
        token=token,
        expires_at=expires_at,
    )


async def list_pending_invites(db: AsyncSession, org_id: uuid.UUID) -> list[PendingInviteResponse]:
    invitations = await list_pending_invitations(db, org_id, datetime.now(UTC))
    return [
        PendingInviteResponse(
            invite_id=invitation.id,
            email=invitation.email,
            role=invitation.role.value,
            created_at=invitation.created_at,
            expires_at=invitation.expires_at,
        )
        for invitation in invitations
    ]


async def revoke_invite(db: AsyncSession, org_id: uuid.UUID, invite_id: uuid.UUID) -> None:
    invitation = await get_invitation(db, org_id, invite_id)
    if invitation is None or invitation.accepted_at is not None:
        raise InviteNotFoundError
    await db.delete(invitation)  # the link stops working immediately
    await db.commit()


async def _usable_invitation(db: AsyncSession, token: str) -> Invitation:
    await enable_system_access(db)  # find the invite before we know its organization
    invitation = await get_invitation_by_token_hash(db, hash_token(token))
    if (
        invitation is None
        or invitation.accepted_at is not None
        or invitation.expires_at <= datetime.now(UTC)
    ):
        raise InvalidInviteError
    return invitation


async def preview_invite(db: AsyncSession, token: str) -> InvitePreviewResponse:
    """What the invite page shows before accepting: which company, which email, which role."""
    invitation = await _usable_invitation(db, token)
    organization = await get_organization(db, invitation.org_id)
    return InvitePreviewResponse(
        organization_name=organization.name if organization else "",
        email=invitation.email,
        role=invitation.role.value,
        expires_at=invitation.expires_at,
    )


async def accept_invite(db: AsyncSession, data: InviteAcceptRequest) -> TokenResponse:
    invitation = await _usable_invitation(db, data.token)

    if await get_user_by_email(db, invitation.email) is not None:
        raise EmailAlreadyRegisteredError

    user = add_user(
        db,
        email=invitation.email,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
    )
    add_membership_to_org(db, user=user, org_id=invitation.org_id, role=invitation.role)
    invitation.accepted_at = datetime.now(UTC)  # one-time use

    try:
        await db.flush()
        tokens = issue_tokens(db, user_id=user.id, org_id=invitation.org_id, role=invitation.role)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise EmailAlreadyRegisteredError from exc
    return tokens
