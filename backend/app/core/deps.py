"""Request dependencies: who is calling, which organization, and what may they do?"""

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import DbSession, set_tenant
from app.core.security import InvalidTokenError, decode_token
from app.models import Membership, Role, User
from app.repositories.organization_repository import get_membership
from app.repositories.user_repository import get_user_by_id

# Reads the "Authorization: Bearer <token>" header (and adds the Authorize button in /docs)
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentMember:
    """The logged-in user plus their membership in the organization from the token."""

    user: User
    membership: Membership

    @property
    def org_id(self) -> uuid.UUID:
        return self.membership.org_id

    @property
    def role(self) -> Role:
        return self.membership.role


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_member(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> CurrentMember:
    if credentials is None:
        raise _unauthorized()
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = uuid.UUID(payload["sub"])
        org_id = uuid.UUID(payload["org"])  # org_id ALWAYS comes from the signed token
    except (InvalidTokenError, KeyError, ValueError):
        raise _unauthorized() from None

    # From here on, the database itself only shows this organization's rows
    await set_tenant(db, org_id)

    user = await get_user_by_id(db, user_id)
    membership = await get_membership(db, user_id, org_id)
    if user is None or not user.is_active or membership is None:
        raise _unauthorized()
    return CurrentMember(user=user, membership=membership)


CurrentMemberDep = Annotated[CurrentMember, Depends(get_current_member)]


def require_admin(member: CurrentMemberDep) -> CurrentMember:
    if member.role not in (Role.OWNER, Role.ADMIN):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return member


AdminMember = Annotated[CurrentMember, Depends(require_admin)]
