"""Request/response shapes for invites and members."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

# Nobody can be invited or promoted to owner: an organization has exactly one owner
AssignableRole = Literal["admin", "member"]


class InviteCreateRequest(BaseModel):
    email: EmailStr
    role: AssignableRole = "member"


class InviteResponse(BaseModel):
    invite_id: uuid.UUID
    email: str
    role: str
    token: str  # shown ONCE, to build the invite link; only its hash is stored
    expires_at: datetime


class PendingInviteResponse(BaseModel):
    invite_id: uuid.UUID
    email: str
    role: str
    created_at: datetime
    expires_at: datetime


class InviteTokenRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class InvitePreviewResponse(BaseModel):
    organization_name: str
    email: str
    role: str
    expires_at: datetime


class InviteAcceptRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)


class MemberResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    joined_at: datetime


class MemberRoleUpdate(BaseModel):
    role: AssignableRole
