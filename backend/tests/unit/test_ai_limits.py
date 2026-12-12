"""AI limit helpers: the daily reset time, and failing open when Redis is down."""

import asyncio
import uuid
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any

from redis.exceptions import RedisError

from app.quotas.ai_limits import daily_quota_key, enforce_ai_limits, seconds_until_utc_midnight


def test_daily_quota_resets_at_midnight_utc() -> None:
    assert seconds_until_utc_midnight(datetime(2026, 12, 12, 23, 59, 30, tzinfo=UTC)) == 30
    assert seconds_until_utc_midnight(datetime(2026, 12, 12, 0, 0, 0, tzinfo=UTC)) == 86400
    assert seconds_until_utc_midnight(datetime(2026, 12, 31, 12, 0, 0, tzinfo=UTC)) == 43200


def test_each_company_gets_its_own_counter_per_day() -> None:
    org_id = uuid.uuid4()
    key = daily_quota_key(org_id, date(2026, 12, 12))
    assert key == f"quota:ai:org:{org_id}:2026-12-12"
    assert key != daily_quota_key(org_id, date(2026, 12, 13))


class BrokenRedis:
    """Pretends Redis is down: every call fails."""

    def pipeline(self, transaction: bool = True) -> Any:
        raise RedisError("Redis is down")


def test_questions_are_still_allowed_when_redis_is_down() -> None:
    request: Any = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(redis=BrokenRedis())))
    member: Any = SimpleNamespace(user=SimpleNamespace(id=uuid.uuid4()), org_id=uuid.uuid4())

    asyncio.run(enforce_ai_limits(request, member))  # no exception = the question is allowed
