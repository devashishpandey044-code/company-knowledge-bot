"""Member endpoints."""

from fastapi import APIRouter

from app.core.database import DbSession
from app.core.deps import CurrentMemberDep
from app.schemas.invites import MemberResponse
from app.services import member_service

router = APIRouter(prefix="/members", tags=["members"])


@router.get("", response_model=list[MemberResponse])
async def list_members(member: CurrentMemberDep, db: DbSession) -> list[MemberResponse]:
    """Everyone in YOUR organization. The org comes from your token, never from the request."""
    return await member_service.list_members(db, member.org_id)
