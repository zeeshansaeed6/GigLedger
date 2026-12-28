"""Rules-first notification parser with Hindi/Telugu digit support and LLM fallback."""

import re
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.config import settings
from app.schemas import ExtractedEarning, NotificationIn, Platform
from app.services.gemini_client import GeminiUnavailableError, generate_json
from app.services.logs import LogStatus
from app.services.validators import normalise_and_validate, parse_date_value, parse_inr

IST = ZoneInfo("Asia/Kolkata")
PROMPT_VERSION = "notification_v1"
PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / f"{PROMPT_VERSION}.txt"

# Devanagari (Hindi) 0-9 and Telugu 0-9 -> ASCII 0-9
_INDIC_DIGIT_MAP = str.maketrans(
    "०१२३४५६७८९౦౧౨౩౪౫౬౭౮౯",
    "01234567890123456789",
)

PACKAGE_TO_PLATFORM: dict[str, Platform] = {
    "in.swiggy.deliveryapp": "swiggy",
    "com.swiggy.deliveryapp": "swiggy",
    "com.application.zomato.delivery": "zomato",
    "com.zomato.delivery": "zomato",
    "com.ubercab.driver": "uber",
    "com.olacabs.oladriver": "ola",
    "com.rapido.rider": "rapido",
    "com.zepto.rider": "zepto",
    "com.grofers.delivery": "blinkit",
    "com.blinkit.partner": "blinkit",
}

_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)
_TRIPS_RE = re.compile(
    r"\b(\d{1,4})\s*(?:(?:trips?|orders?|rides?|deliveries)\b|ऑर्डर|ट्रिप|ట్రిప్పులు|ఆర్డర్లు)",
    re.IGNORECASE,
)
_HOURS_RE = re.compile(
    r"\b(\d{1,2}\s*(?:h|hr|hrs)\s*(?:\d{1,2}\s*(?:m|min|mins))?)\b",
    re.IGNORECASE,
)
_EXPLICIT_DATE_RE = re.compile(
    r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b",
)
_TODAY_RE = re.compile(r"(?:\btoday\b|आज|ఈ\s*రోజు)", re.IGNORECASE)
_WEEKLY_RE = re.compile(r"(?:\bweekly\b|\bweek\b|साप्ताहिक|వారం)", re.IGNORECASE)
_MONTHLY_RE = re.compile(r"(?:\bmonthly\b|\bmonth\b|मासिक|నెల)", re.IGNORECASE)
_DAILY_RE = re.compile(r"(?:\bdaily\b|\btoday\b|आज|ఈ\s*రోజు)", re.IGNORECASE)
_INCENTIVE_RE = re.compile(
    r"(?:incentive|bonus|surge|बोनस|బోనస్)[^\d₹]*(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)

NOTIFICATION_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "platform": {"type": "STRING", "nullable": True},
        "periodType": {"type": "STRING", "nullable": True},
        "dateFrom": {"type": "STRING", "nullable": True},
        "dateTo": {"type": "STRING", "nullable": True},
        "amountInr": {"type": "NUMBER", "nullable": True},
        "trips": {"type": "INTEGER", "nullable": True},
        "onlineHours": {"type": "NUMBER", "nullable": True},
        "incentivesInr": {"type": "NUMBER", "nullable": True},
        "confidence": {
            "type": "OBJECT",
            "properties": {
                "platform": {"type": "NUMBER"},
                "periodType": {"type": "NUMBER"},
                "dateFrom": {"type": "NUMBER"},
                "dateTo": {"type": "NUMBER"},
                "amountInr": {"type": "NUMBER"},
                "trips": {"type": "NUMBER"},
                "onlineHours": {"type": "NUMBER"},
                "incentivesInr": {"type": "NUMBER"},
            },
        },
    },
}


def normalise_indic_digits(text: str) -> str:
    """Translate Hindi (Devanagari) and Telugu digits to ASCII 0-9."""
    return text.translate(_INDIC_DIGIT_MAP)


def _parse_posted_at_ist(posted_at: str) -> date | None:
    try:
        dt = datetime.fromisoformat(posted_at)
        if dt.tzinfo is None:
            return dt.date()
        return dt.astimezone(IST).date()
    except ValueError:
        return None


def _infer_period_and_dates(
    text: str, posted_at: str
) -> tuple[str | None, date | None, date | None]:
    explicit = _EXPLICIT_DATE_RE.search(text)
    if explicit:
        parsed_date = parse_date_value(explicit.group(1))
    elif _TODAY_RE.search(text):
        parsed_date = _parse_posted_at_ist(posted_at)
    else:
        parsed_date = None

    if _WEEKLY_RE.search(text):
        period = "weekly"
    elif _MONTHLY_RE.search(text):
        period = "monthly"
    elif _DAILY_RE.search(text) or parsed_date is not None:
        period = "daily"
    else:
        period = None

    return period, parsed_date, parsed_date


def parse_with_rules(body: NotificationIn) -> ExtractedEarning | None:
    """Try deterministic regex rules for a recognised package. Returns None if no rule matches."""
    platform = PACKAGE_TO_PLATFORM.get(body.package.strip())
    if platform is None:
        return None

    combined = normalise_indic_digits(f"{body.title or ''} {body.text or ''}").strip()
    if not combined:
        return None

    amt_match = _AMOUNT_RE.search(combined)
    if not amt_match:
        return None

    amount = parse_inr(amt_match.group(1))
    if amount is None:
        return None

    trips_match = _TRIPS_RE.search(combined)
    hours_match = _HOURS_RE.search(combined)
    inc_match = _INCENTIVE_RE.search(combined)
    period_type, date_from, date_to = _infer_period_and_dates(combined, body.postedAt)

    raw: dict[str, Any] = {
        "platform": platform,
        "periodType": period_type,
        "dateFrom": date_from,
        "dateTo": date_to,
        "amountInr": amount,
        "trips": int(trips_match.group(1)) if trips_match else None,
        "onlineHours": hours_match.group(1) if hours_match else None,
        "incentivesInr": parse_inr(inc_match.group(1)) if inc_match else None,
        "confidence": {
            "platform": 0.95,
            "periodType": 0.95 if period_type else 0.0,
            "dateFrom": 0.95 if date_from else 0.0,
            "dateTo": 0.95 if date_to else 0.0,
            "amountInr": 0.95,
        },
    }
    return normalise_and_validate(
        raw,
        hint_platform=platform,
        model="rules",
        prompt_version=PROMPT_VERSION,
    )


async def parse_notification(body: NotificationIn) -> tuple[ExtractedEarning, LogStatus]:
    """Parse an earnings notification: unknown -> null/low, else rules -> LLM fallback."""
    platform = PACKAGE_TO_PLATFORM.get(body.package.strip())
    if platform is None:
        return (
            ExtractedEarning(
                platform=None,
                confidence={"platform": 0.1, "dateFrom": 0.0, "amountInr": 0.0},
                needsReview=["platform", "dateFrom", "amountInr"],
                model="rules",
                promptVersion=PROMPT_VERSION,
            ),
            "ok",
        )

    rule_hit = parse_with_rules(body)
    if rule_hit is not None:
        return rule_hit, "ok"

    base_prompt = PROMPT_PATH.read_text(encoding="utf-8").strip()
    clean_title = normalise_indic_digits(body.title or "")
    clean_text = normalise_indic_digits(body.text or "")
    prompt = (
        f"{base_prompt}\n\n"
        f"package: {body.package}\n"
        f"platform: {platform}\n"
        f"postedAt: {body.postedAt}\n"
        f"title: {clean_title}\n"
        f"text: {clean_text}"
    )

    try:
        raw_json = await generate_json(
            prompt=prompt,
            response_schema=NOTIFICATION_RESPONSE_SCHEMA,
        )
        raw_conf = raw_json.get("confidence")
        if isinstance(raw_conf, dict):
            raw_json["confidence"] = {
                k: min(0.8, float(v))
                for k, v in raw_conf.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool)
            }
        draft = normalise_and_validate(
            raw_json,
            hint_platform=platform,
            model=settings.gemini_model,
            prompt_version=PROMPT_VERSION,
        )
        return draft, "ok"
    except GeminiUnavailableError:
        return (
            ExtractedEarning(
                platform=platform,
                confidence={"platform": 0.8, "dateFrom": 0.0, "amountInr": 0.0},
                needsReview=["dateFrom", "amountInr"],
                model="fallback-manual",
                promptVersion=PROMPT_VERSION,
            ),
            "fallback",
        )
