"""Normalisation and independent validation for extracted earnings."""

import re
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.schemas import ExtractedEarning, Period, Platform

IST = ZoneInfo("Asia/Kolkata")

ALLOWED_PLATFORMS: set[str] = {
    "swiggy",
    "zomato",
    "uber",
    "ola",
    "rapido",
    "zepto",
    "blinkit",
    "other",
}
ALLOWED_PERIODS: set[str] = {"daily", "weekly", "monthly"}
MAX_AGE_DAYS = 366
CONFIDENCE_REVIEW_THRESHOLD = 0.7

_PLATFORM_ALIASES: dict[str, Platform] = {
    "swiggy": "swiggy",
    "swiggy delivery": "swiggy",
    "swiggy instamart": "swiggy",
    "zomato": "zomato",
    "zomato delivery": "zomato",
    "uber": "uber",
    "uber driver": "uber",
    "ola": "ola",
    "ola driver": "ola",
    "rapido": "rapido",
    "rapido captain": "rapido",
    "zepto": "zepto",
    "blinkit": "blinkit",
    "grofers": "blinkit",
    "other": "other",
}

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%d %b %Y",
    "%d %B %Y",
    "%b %d, %Y",
    "%B %d, %Y",
)


def parse_inr(value: Any) -> float | None:
    """Parse Indian rupee strings like 'Rs 1,234.50' or '₹1,234' into a float."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    if not isinstance(value, str):
        return None
    cleaned = re.sub(r"(?i)(?:rs\.?|inr|₹|\s|,)", "", value).strip()
    if not cleaned:
        return None
    try:
        return round(float(cleaned), 2)
    except ValueError:
        return None


def parse_int(value: Any) -> int | None:
    """Parse an integer count (e.g. trips) without guessing."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str):
        cleaned = re.sub(r"[,\s]", "", value)
        if re.fullmatch(r"-?\d+", cleaned):
            return int(cleaned)
    return None


def parse_date_value(value: Any) -> date | None:
    """Parse ISO or common Indian date strings into a date object."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def parse_duration_hours(value: Any) -> float | None:
    """Parse decimal hours or strings like '6h 20m', '6:20', '45m' into decimal hours."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    if not text:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return round(float(text), 2)

    hm = re.search(
        r"(\d+)\s*(?:h|hr|hrs|hour|hours)\s*(?:(\d+)\s*(?:m|min|mins|minute|minutes))?", text
    )
    if hm:
        hours = int(hm.group(1))
        mins = int(hm.group(2) or 0)
        return round(hours + mins / 60.0, 2)

    m_only = re.fullmatch(r"(\d+)\s*(?:m|min|mins|minute|minutes)", text)
    if m_only:
        return round(int(m_only.group(1)) / 60.0, 2)

    colon = re.fullmatch(r"(\d+):(\d{1,2})", text)
    if colon:
        hours = int(colon.group(1))
        mins = int(colon.group(2))
        if mins < 60:
            return round(hours + mins / 60.0, 2)

    return None


def normalise_platform(value: Any) -> Platform | None:
    """Map raw platform text to the allowed Platform literal."""
    if not isinstance(value, str):
        return None
    key = value.strip().lower()
    if key in _PLATFORM_ALIASES:
        return _PLATFORM_ALIASES[key]
    for alias, target in _PLATFORM_ALIASES.items():
        if alias != "other" and re.search(rf"\b{re.escape(alias)}\b", key):
            return target
    return None


def normalise_period(value: Any) -> Period | None:
    """Map raw period text to daily, weekly, or monthly."""
    if not isinstance(value, str):
        return None
    key = value.strip().lower()
    if key in ALLOWED_PERIODS:
        return key  # type: ignore[return-value]
    return None


def _clamp_confidence(raw_conf: Any) -> dict[str, float]:
    if not isinstance(raw_conf, dict):
        return {}
    out: dict[str, float] = {}
    for k, v in raw_conf.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[str(k)] = round(max(0.0, min(1.0, float(v))), 2)
    return out


def normalise_and_validate(
    raw: dict[str, Any],
    hint_platform: Platform | None = None,
    model: str = "unconfigured",
    prompt_version: str = "screenshot_v1",
    today: date | None = None,
) -> ExtractedEarning:
    """Normalise model/OCR output and enforce independent domain validation."""
    ref_today = today or datetime.now(IST).date()
    oldest_allowed = ref_today - timedelta(days=MAX_AGE_DAYS)

    platform = normalise_platform(raw.get("platform"))
    if platform is None and hint_platform is not None:
        platform = hint_platform

    period_type = normalise_period(raw.get("periodType"))
    date_from = parse_date_value(raw.get("dateFrom"))
    date_to = parse_date_value(raw.get("dateTo"))
    amount_inr = parse_inr(raw.get("amountInr"))
    trips = parse_int(raw.get("trips"))
    online_hours = parse_duration_hours(raw.get("onlineHours"))
    incentives_inr = parse_inr(raw.get("incentivesInr"))
    confidence = _clamp_confidence(raw.get("confidence"))
    needs_review: list[str] = []

    def flag(field: str, max_conf: float = 0.2) -> None:
        if field not in needs_review:
            needs_review.append(field)
        if field in confidence:
            confidence[field] = min(confidence[field], max_conf)
        else:
            confidence[field] = max_conf

    if amount_inr is not None and not (0 <= amount_inr <= 500000):
        amount_inr = None
        flag("amountInr")

    if trips is not None and not (0 <= trips <= 5000):
        trips = None
        flag("trips")

    if online_hours is not None:
        max_hours = 24.0 if period_type == "daily" else 744.0
        if not (0 <= online_hours <= max_hours):
            online_hours = None
            flag("onlineHours")

    if incentives_inr is not None and incentives_inr < 0:
        incentives_inr = None
        flag("incentivesInr")

    if date_from is not None and (date_from > ref_today or date_from < oldest_allowed):
        date_from = None
        flag("dateFrom")

    if date_to is not None and (date_to > ref_today or date_to < oldest_allowed):
        date_to = None
        flag("dateTo")

    if date_from is not None and date_to is not None and date_from > date_to:
        date_from = None
        date_to = None
        flag("dateFrom")
        flag("dateTo")

    for req_field, val in (
        ("platform", platform),
        ("dateFrom", date_from),
        ("amountInr", amount_inr),
    ):
        if (
            val is None or confidence.get(req_field, 0.0) < CONFIDENCE_REVIEW_THRESHOLD
        ) and req_field not in needs_review:
            needs_review.append(req_field)

    return ExtractedEarning(
        platform=platform,
        periodType=period_type,
        dateFrom=date_from,
        dateTo=date_to,
        amountInr=amount_inr,
        trips=trips,
        onlineHours=online_hours,
        incentivesInr=incentives_inr,
        confidence=confidence,
        needsReview=needs_review,
        model=model,
        promptVersion=prompt_version,
    )
