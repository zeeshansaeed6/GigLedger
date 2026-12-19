from datetime import date
from typing import Literal

from pydantic import BaseModel


class ExtractedEarning(BaseModel):
    """Draft earning. None means unreadable."""

    platform: str | None = None
    periodType: Literal["daily", "weekly", "monthly"] | None = None
    dateFrom: date | None = None
    dateTo: date | None = None
    amountInr: float | None = None
    trips: int | None = None
    onlineHours: float | None = None
    incentivesInr: float | None = None
    confidence: dict[str, float] = {}
    needsReview: list[str] = []


class NotificationIn(BaseModel):
    package: str
    title: str | None = None
    text: str | None = None
    postedAt: str


class AppealIn(BaseModel):
    language: Literal["en", "hi", "te"] = "en"
    facts: dict = {}
