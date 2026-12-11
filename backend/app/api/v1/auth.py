"""Authentication endpoints."""

from fastapi import APIRouter, HTTPException, status

from app.core.database import DbSession
from app.schemas.auth import SignupRequest, TokenResponse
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
