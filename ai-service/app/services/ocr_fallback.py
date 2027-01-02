"""Optional Tesseract OCR + regex fallback when Gemini is unavailable."""

import io
import logging
import re
from typing import Any

import pytesseract
from PIL import Image

from app.config import settings
from app.schemas import ExtractedEarning, Platform
from app.services.validators import normalise_and_validate

logger = logging.getLogger(__name__)

_ALL_FIELDS = ["platform", "periodType", "dateFrom", "amountInr", "trips", "onlineHours"]
_AMOUNT_RE = re.compile(r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d{1,2})?)", re.IGNORECASE)
_TRIPS_RE = re.compile(r"(\d{1,4})\s*(?:trips?|orders?|rides?|deliveries)", re.IGNORECASE)
_HOURS_RE = re.compile(
    r"(\d{1,2}\s*(?:hours|hour|hrs|hr|h)\s*(?:\d{1,2}\s*(?:minutes|minute|mins|min|m))?)",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b")


def parse_ocr_text(text: str) -> dict[str, Any]:
    """Extract best-effort fields from raw OCR text."""
    lower = text.lower()
    platform: str | None = None
    for candidate in ("swiggy", "zomato", "uber", "ola", "rapido", "zepto", "blinkit"):
        if re.search(rf"\b{candidate}\b", lower):
            platform = candidate
            break

    amount_match = _AMOUNT_RE.search(text)
    trips_match = _TRIPS_RE.search(text)
    hours_match = _HOURS_RE.search(text)
    date_match = _DATE_RE.search(text)

    return {
        "platform": platform,
        "periodType": "daily" if "today" in lower or "daily" in lower else None,
        "dateFrom": date_match.group(1) if date_match else None,
        "dateTo": date_match.group(1) if date_match else None,
        "amountInr": amount_match.group(1) if amount_match else None,
        "trips": int(trips_match.group(1)) if trips_match else None,
        "onlineHours": hours_match.group(1) if hours_match else None,
        "confidence": {
            "platform": 0.6 if platform else 0.0,
            "dateFrom": 0.5 if date_match else 0.0,
            "amountInr": 0.6 if amount_match else 0.0,
        },
    }


def empty_manual_draft(
    hint_platform: Platform | None = None,
    model: str = "fallback-manual",
    prompt_version: str = "screenshot_v1",
) -> ExtractedEarning:
    """Return an empty draft with every field marked for manual review."""
    return ExtractedEarning(
        platform=hint_platform,
        confidence={f: 0.0 for f in _ALL_FIELDS},
        needsReview=list(_ALL_FIELDS),
        model=model,
        promptVersion=prompt_version,
    )


def run_ocr_fallback(
    image_bytes: bytes,
    hint_platform: Platform | None = None,
    prompt_version: str = "screenshot_v1",
) -> ExtractedEarning:
    """Run pytesseract if enabled; otherwise return an empty manual-entry draft."""
    if not settings.tesseract_enabled:
        return empty_manual_draft(hint_platform=hint_platform, prompt_version=prompt_version)

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            text = pytesseract.image_to_string(img)
        raw = parse_ocr_text(text)
        return normalise_and_validate(
            raw,
            hint_platform=hint_platform,
            model="tesseract-fallback",
            prompt_version=prompt_version,
        )
    except Exception as exc:  # noqa: BLE001 - fallback must never fail the request
        logger.warning("Tesseract fallback failed: %s", type(exc).__name__)
        return empty_manual_draft(hint_platform=hint_platform, prompt_version=prompt_version)
