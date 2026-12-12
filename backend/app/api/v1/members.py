"""Member endpoints."""

import uuid

from fastapi import APIRouter, HTTPException, Response, status

from app.core.database import DbSession
from app.core.deps import AdminMember, CurrentMemberDep
from app.schemas.invites import MemberResponse, MemberRoleUpdate
from app.services import member_service

router = APIRouter(prefix="/members", tags=["members"])


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")


@router.get("", response_model=list[MemberResponse])
async def list_members(member: CurrentMemberDep, db: DbSession) -> list[MemberResponse]:
    """Everyone in YOUR organization. The org comes from your token, never from the request."""
    return await member_service.list_members(db, member.org_id)


@router.patch("/{user_id}", response_model=MemberResponse)
async def change_role(
    user_id: uuid.UUID, data: MemberRoleUpdate, member: AdminMember, db: DbSession
) -> MemberResponse:
    """Make someone an admin or a member (owners and admins only)."""
    try:
        return await member_service.change_role(db, member, user_id, data.role)
    except member_service.MemberNotFoundError:
        raise _not_found() from None
    except member_service.MemberChangeNotAllowedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from None


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(user_id: uuid.UUID, member: AdminMember, db: DbSession) -> Response:
    """Remove someone from YOUR organization and sign them out (owners and admins only)."""
    try:
        await member_service.remove_member(db, member, user_id)
    except member_service.MemberNotFoundError:
        raise _not_found() from None
    except member_service.MemberChangeNotAllowedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
