"""Invite endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.core.database import DbSession
from app.core.deps import AdminMember
from app.core.rate_limit import limit_auth_requests_per_ip
from app.core.refresh_cookie import set_refresh_cookie
from app.schemas.auth import TokenResponse
from app.schemas.invites import InviteAcceptRequest, InviteCreateRequest, InviteResponse
from app.services import invite_service
from app.services.auth_service import EmailAlreadyRegisteredError

router = APIRouter(prefix="/invites", tags=["invites"])


@router.post("", response_model=InviteResponse, status_code=status.HTTP_201_CREATED)
async def create_invite(
    data: InviteCreateRequest, member: AdminMember, db: DbSession
) -> InviteResponse:
    """Invite someone to YOUR organization (owners and admins only)."""
    return await invite_service.create_invite(
        db, org_id=member.org_id, invited_by=member.user.id, data=data
    )


@router.post(
    "/accept",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_auth_requests_per_ip)],
)
async def accept_invite(
    data: InviteAcceptRequest, db: DbSession, response: Response
) -> TokenResponse:
    """Accept an invite: create the account, join the organization, and log in."""
    try:
        tokens = await invite_service.accept_invite(db, data)
    except invite_service.InvalidInviteError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invite is invalid or expired"
        ) from None
    except EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email is already registered"
        ) from None
    set_refresh_cookie(response, tokens.refresh_token)
    return tokens
