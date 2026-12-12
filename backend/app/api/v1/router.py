"""Combines every v1 router into one. New features get added here."""

from fastapi import APIRouter

from app.api.v1 import (
    ask,
    auth,
    chunks,
    conversations,
    documents,
    health,
    invites,
    members,
    search,
    usage,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(invites.router)
api_router.include_router(members.router)
api_router.include_router(documents.router)
api_router.include_router(chunks.router)
api_router.include_router(search.router)
api_router.include_router(ask.router)
api_router.include_router(conversations.router)
api_router.include_router(usage.router)
