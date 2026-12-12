"""Rate limiting with Redis: slows down password guessing and request floods."""

import hashlib
import logging

from fastapi import HTTPException, Request, status
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def get_redis(request: Request) -> Redis | None:
    """The shared Redis client created at startup (None when not set up, e.g. in unit tests)."""
    redis: Redis | None = getattr(request.app.state, "redis", None)
    return redis


def _too_many_requests(retry_after_seconds: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Too many attempts. Please try again later.",
        headers={"Retry-After": str(max(retry_after_seconds, 1))},
    )


async def increment_counter(redis: Redis, key: str, window_seconds: int) -> tuple[int, int]:
    """Add 1 to a counter that deletes itself after the window. Returns (count, seconds left)."""
    async with redis.pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, window_seconds, nx=True)  # start the timer only on the first hit
        pipe.ttl(key)
        count, _, ttl = await pipe.execute()
    return int(count), int(ttl)


# ---------- Limit 1: requests per IP address ----------
async def limit_auth_requests_per_ip(request: Request) -> None:
    """Dependency: cap how often one IP address can call the auth endpoints."""
    settings = get_settings()
    redis = get_redis(request)
    if redis is None or not settings.rate_limit_enabled:
        return

    # Behind the Caddy proxy, uvicorn --proxy-headers puts the visitor's real IP here
    ip = request.client.host if request.client else "unknown"
    try:
        count, ttl = await increment_counter(redis, f"rl:auth:ip:{ip}", 60)
    except RedisError:
        logger.warning("Rate limiter unavailable (Redis error); allowing the request")
        return  # fail open: a cache problem shouldn't lock everyone out

    if count > settings.auth_requests_per_ip_per_minute:
        raise _too_many_requests(ttl)


# ---------- Limit 2: failed logins per account ----------
def _login_failures_key(email: str) -> str:
    # Hash the email so raw addresses are never stored in Redis
    digest = hashlib.sha256(email.strip().lower().encode()).hexdigest()
    return f"rl:login-failures:{digest}"


async def ensure_login_not_locked(request: Request, email: str) -> None:
    """Refuse the login attempt if this account had too many recent failures."""
    settings = get_settings()
    redis = get_redis(request)
    if redis is None or not settings.rate_limit_enabled:
        return

    key = _login_failures_key(email)
    try:
        failures = await redis.get(key)
        ttl = await redis.ttl(key)
    except RedisError:
        logger.warning("Rate limiter unavailable (Redis error); allowing the request")
        return

    if failures is not None and int(failures) >= settings.login_max_failures:
        raise _too_many_requests(ttl)


async def record_login_failure(request: Request, email: str) -> None:
    settings = get_settings()
    redis = get_redis(request)
    if redis is None or not settings.rate_limit_enabled:
        return
    try:
        await increment_counter(redis, _login_failures_key(email), settings.login_lockout_seconds)
    except RedisError:
        logger.warning("Rate limiter unavailable (Redis error); failure not recorded")


async def clear_login_failures(request: Request, email: str) -> None:
    redis = get_redis(request)
    if redis is None:
        return
    try:
        await redis.delete(_login_failures_key(email))
    except RedisError:
        logger.warning("Rate limiter unavailable (Redis error); failures not cleared")
