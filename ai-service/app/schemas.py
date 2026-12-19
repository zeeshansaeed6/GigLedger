from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Platform = Literal["swiggy", "zomato", "uber", "ola", "rapido", "zepto", "blinkit", "other"]
Period = Literal["daily", "weekly", "monthly", "trip"]
Language = Literal["en", "hi", "te"]


class ExtractedEarning(BaseModel):
    """Draft earning returned to core-api. None means unreadable."""

    platform: Platform | None = None
    periodType: Period | None = None
    dateFrom: date | None = None
    dateTo: date | None = None
    amountInr: float | None = Field(default=None, ge=0, le=500000)
    trips: int | None = Field(default=None, ge=0, le=1000)
    onlineHours: float | None = Field(default=None, ge=0, le=744)
    incentivesInr: float | None = Field(default=None, ge=0)
    confidence: dict[str, float] = Field(default_factory=dict)
    needsReview: list[str] = Field(default_factory=list)
    model: str = "stub"
    promptVersion: str = "stub"


class NotificationIn(BaseModel):
    """Allow-listed Android notification payload from core-api."""

    package: str = Field(min_length=1, max_length=256)
    title: str | None = Field(default=None, max_length=512)
    text: str | None = Field(default=None, max_length=2048)
    postedAt: str = Field(min_length=1, max_length=64)


class WorkerSummary(BaseModel):
    """Aggregated worker history supplied by core-api for appeal context."""

    monthsActive: int | None = Field(default=None, ge=0, le=600)
    totalTrips: int | None = Field(default=None, ge=0, le=1000000)
    avgWeeklyEarningsInr: float | None = Field(default=None, ge=0, le=500000)


class AppealIn(BaseModel):
    """Incident facts supplied by core-api for drafting an appeal letter."""

    platform: Platform | str = "other"
    occurredOn: date | None = None
    reasonStated: str = Field(default="", max_length=1000)
    workerSummary: WorkerSummary = Field(default_factory=WorkerSummary)
    workerStatement: str = Field(default="", max_length=4000)
    language: Language = "en"


class AppealOut(BaseModel):
    """Editable draft appeal letter with explicit placeholders and disclaimer."""

    subject: str
    body: str
    placeholders: list[str] = Field(default_factory=list)
    disclaimer: str = "This is a draft to help you write your own request. It is not legal advice."
    model: str = "stub"
    promptVersion: str = "stub"


class HealthOut(BaseModel):
    """Liveness response for hosting and core-api checks."""

    status: str = "ok"
    model: str = "unconfigured"
