"""Usage endpoint: how much of today's AI question limit your company has used."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, status
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.deps import CurrentMemberDep
from app.core.rate_limit import get_redis
from app.quotas.ai_limits import daily_quota_key, seconds_until_utc_midnight
from app.schemas.usage import UsageResponse

router = APIRouter(prefix="/usage", tags=["usage"])


@router.get("", response_model=UsageResponse)
async def get_usage(request: Request, member: CurrentMemberDep) -> UsageResponse:
    """AI questions YOUR company has asked today, and how many are left."""
    redis = get_redis(request)
    unavailable = HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Usage data is unavailable"
    )
    if redis is None:
        raise unavailable

    now = datetime.now(UTC)
    try:
        used = int(await redis.get(daily_quota_key(member.org_id, now.date())) or 0)
    except RedisError:
        raise unavailable from None

    limit = get_settings().ai_questions_per_org_per_day
    return UsageResponse(
        date=now.date(),
        questions_used=used,
        daily_limit=limit,
        remaining=max(limit - used, 0),
        resets_in_seconds=seconds_until_utc_midnight(now),
    )
