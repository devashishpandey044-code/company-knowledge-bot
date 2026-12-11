"""Authentication endpoints."""

from fastapi import APIRouter, HTTPException, Response, status

from app.core.database import DbSession
from app.core.deps import CurrentMemberDep
from app.schemas.auth import (
    LoginRequest,
    MeResponse,
    RefreshRequest,
    SignupRequest,
    TokenResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(data: SignupRequest, db: DbSession) -> TokenResponse:
    """Create a user, their organization (as owner), and log them in."""
    try:
        return await auth_service.signup(db, data)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email is already registered"
        ) from None


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: DbSession) -> TokenResponse:
    """Log in with email and password."""
    try:
        return await auth_service.login(db, data)
    except auth_service.InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        ) from None


@router.post("/refresh", response_model=TokenResponse)
async def refresh(data: RefreshRequest, db: DbSession) -> TokenResponse:
    """Swap a refresh token for a new token pair (the old refresh token stops working)."""
    try:
        return await auth_service.refresh(db, data.refresh_token)
    except auth_service.InvalidRefreshTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        ) from None


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshRequest, db: DbSession) -> Response:
    """Cancel a refresh token."""
    await auth_service.logout(db, data.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=MeResponse)
async def me(member: CurrentMemberDep) -> MeResponse:
    """Who am I? Requires a valid access token."""
    return MeResponse(
        user_id=member.user.id,
        email=member.user.email,
        full_name=member.user.full_name,
        org_id=member.org_id,
        role=member.role.value,
    )
