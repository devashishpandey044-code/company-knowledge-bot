"""Authentication endpoints."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status

from app.core.database import DbSession
from app.core.deps import CurrentMemberDep
from app.core.rate_limit import (
    clear_login_failures,
    ensure_login_not_locked,
    limit_auth_requests_per_ip,
    record_login_failure,
)
from app.core.refresh_cookie import REFRESH_COOKIE, clear_refresh_cookie, set_refresh_cookie
from app.repositories.organization_repository import get_organization
from app.schemas.auth import (
    LoginRequest,
    MeResponse,
    RefreshRequest,
    SignupRequest,
    TokenResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

rate_limited = [Depends(limit_auth_requests_per_ip)]

# Browsers send the refresh token as a cookie; API clients can still send it in the body
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def _invalid_refresh_token() -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")


@router.post(
    "/signup",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=rate_limited,
)
async def signup(data: SignupRequest, db: DbSession, response: Response) -> TokenResponse:
    """Create a user, their organization (as owner), and log them in."""
    try:
        tokens = await auth_service.signup(db, data)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email is already registered"
        ) from None
    set_refresh_cookie(response, tokens.refresh_token)
    return tokens


@router.post("/login", response_model=TokenResponse, dependencies=rate_limited)
async def login(
    data: LoginRequest, db: DbSession, request: Request, response: Response
) -> TokenResponse:
    """Log in with email and password. Too many failures lock the account for a while."""
    await ensure_login_not_locked(request, data.email)
    try:
        tokens = await auth_service.login(db, data)
    except auth_service.InvalidCredentialsError:
        await record_login_failure(request, data.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        ) from None
    await clear_login_failures(request, data.email)
    set_refresh_cookie(response, tokens.refresh_token)
    return tokens


@router.post("/refresh", response_model=TokenResponse, dependencies=rate_limited)
async def refresh(
    db: DbSession,
    response: Response,
    refresh_cookie: RefreshCookie = None,
    data: RefreshRequest | None = None,
) -> TokenResponse:
    """Swap a refresh token (body or cookie) for a new pair; the old one stops working."""
    token = data.refresh_token if data else refresh_cookie
    if not token:
        raise _invalid_refresh_token()
    try:
        tokens = await auth_service.refresh(db, token)
    except auth_service.InvalidRefreshTokenError:
        clear_refresh_cookie(response)
        raise _invalid_refresh_token() from None
    set_refresh_cookie(response, tokens.refresh_token)
    return tokens


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    db: DbSession,
    refresh_cookie: RefreshCookie = None,
    data: RefreshRequest | None = None,
) -> Response:
    """Cancel a refresh token (body or cookie) and remove the cookie."""
    token = data.refresh_token if data else refresh_cookie
    if token:
        await auth_service.logout(db, token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_refresh_cookie(response)
    return response


@router.get("/me", response_model=MeResponse)
async def me(member: CurrentMemberDep, db: DbSession) -> MeResponse:
    """Who am I, and in which organization? Requires a valid access token."""
    organization = await get_organization(db, member.org_id)
    return MeResponse(
        user_id=member.user.id,
        email=member.user.email,
        full_name=member.user.full_name,
        org_id=member.org_id,
        organization_name=organization.name if organization else "",
        role=member.role.value,
    )
