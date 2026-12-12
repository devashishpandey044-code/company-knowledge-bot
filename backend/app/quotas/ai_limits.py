"""Limits on AI questions, so one person or company can't use up the whole LLM quota.

1. Per person: at most N questions per minute (stops runaway scripts and abuse)
2. Per company: at most N questions per day (keeps costs predictable, like a plan limit)
"""

import logging
import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import HTTPException, Request, status
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.deps import CurrentMemberDep
from app.core.rate_limit import get_redis, increment_counter

logger = logging.getLogger(__name__)

TWO_DAYS = 2 * 24 * 60 * 60


def seconds_until_utc_midnight(now: datetime) -> int:
    """Daily quotas reset at midnight UTC (the same moment for every company)."""
    tomorrow = (now + timedelta(days=1)).date()
    midnight = datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=UTC)
    return max(int((midnight - now).total_seconds()), 1)


def daily_quota_key(org_id: uuid.UUID, day: date) -> str:
    return f"quota:ai:org:{org_id}:{day.isoformat()}"


def _limit_reached(detail: str, retry_after_seconds: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=detail,
        headers={"Retry-After": str(max(retry_after_seconds, 1))},
    )


async def enforce_ai_limits(request: Request, member: CurrentMemberDep) -> None:
    """Dependency for every endpoint that calls the LLM. Refuses with 429 when over a limit."""
    settings = get_settings()
    redis = get_redis(request)
    if redis is None or not settings.rate_limit_enabled:
        return

    now = datetime.now(UTC)
    try:
        # 1. Per person, per minute
        count, ttl = await increment_counter(redis, f"rl:ai:user:{member.user.id}", 60)
        if count > settings.ai_questions_per_user_per_minute:
            raise _limit_reached("You're asking very quickly. Please wait a moment.", ttl)

        # 2. Per company, per day (the counter deletes itself after two days)
        key = daily_quota_key(member.org_id, now.date())
        used, _ = await increment_counter(redis, key, TWO_DAYS)
        if used > settings.ai_questions_per_org_per_day:
            await redis.decr(key)  # a refused question doesn't count as used
            raise _limit_reached(
                "Your company has used today's AI question limit. It resets at midnight UTC.",
                seconds_until_utc_midnight(now),
            )
    except RedisError:
        logger.warning("AI limits unavailable (Redis error); allowing the request")
        # fail open: a cache problem shouldn't stop everyone from working
