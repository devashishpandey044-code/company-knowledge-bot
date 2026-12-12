"""Invite endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.core.database import DbSession
from app.core.deps import AdminMember
from app.core.rate_limit import limit_auth_requests_per_ip
from app.core.refresh_cookie import set_refresh_cookie
from app.schemas.auth import TokenResponse
from app.schemas.invites import (
    InviteAcceptRequest,
    InviteCreateRequest,
    InvitePreviewResponse,
    InviteResponse,
    InviteTokenRequest,
    PendingInviteResponse,
)
from app.services import invite_service
from app.services.auth_service import EmailAlreadyRegisteredError

router = APIRouter(prefix="/invites", tags=["invites"])

rate_limited = [Depends(limit_auth_requests_per_ip)]


def _invalid_invite() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail="Invite is invalid or expired"
    )


@router.post("", response_model=InviteResponse, status_code=status.HTTP_201_CREATED)
async def create_invite(
    data: InviteCreateRequest, member: AdminMember, db: DbSession
) -> InviteResponse:
    """Invite someone to YOUR organization (owners and admins only)."""
    return await invite_service.create_invite(
        db, org_id=member.org_id, invited_by=member.user.id, data=data
    )


@router.get("", response_model=list[PendingInviteResponse])
async def list_invites(member: AdminMember, db: DbSession) -> list[PendingInviteResponse]:
    """Invites that haven't been accepted yet (owners and admins only)."""
    return await invite_service.list_pending_invites(db, member.org_id)


@router.delete("/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invite(invite_id: uuid.UUID, member: AdminMember, db: DbSession) -> Response:
    """Cancel an invite: its link stops working immediately."""
    try:
        await invite_service.revoke_invite(db, member.org_id, invite_id)
    except invite_service.InviteNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Invite not found"
        ) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/preview", response_model=InvitePreviewResponse, dependencies=rate_limited)
async def preview_invite(data: InviteTokenRequest, db: DbSession) -> InvitePreviewResponse:
    """Who is inviting you, and as what? Shown on the invite page before you accept."""
    try:
        return await invite_service.preview_invite(db, data.token)
    except invite_service.InvalidInviteError:
        raise _invalid_invite() from None


@router.post(
    "/accept",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=rate_limited,
)
async def accept_invite(
    data: InviteAcceptRequest, db: DbSession, response: Response
) -> TokenResponse:
    """Accept an invite: create the account, join the organization, and log in."""
    try:
        tokens = await invite_service.accept_invite(db, data)
    except invite_service.InvalidInviteError:
        raise _invalid_invite() from None
    except EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email is already registered"
        ) from None
    set_refresh_cookie(response, tokens.refresh_token)
    return tokens
