"""Response shape for a company's AI usage."""

from datetime import date

from pydantic import BaseModel


class UsageResponse(BaseModel):
    date: date  # today, in UTC
    questions_used: int
    daily_limit: int
    remaining: int
    resets_in_seconds: int
