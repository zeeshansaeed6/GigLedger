"""Screenshot extraction pipeline: clean -> cache -> Gemini -> fallback -> validate."""

import asyncio
import hashlib
from pathlib import Path
from typing import Any

from app.config import settings
from app.schemas import ExtractedEarning, Platform
from app.services.cache import extraction_cache
from app.services.gemini_client import GeminiUnavailableError, generate_json
from app.services.image_utils import clean_image
from app.services.logs import LogStatus
from app.services.ocr_fallback import run_ocr_fallback
from app.services.validators import normalise_and_validate

PROMPT_VERSION = "screenshot_v1"
PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / f"{PROMPT_VERSION}.txt"

SCREENSHOT_RESPONSE_SCHEMA: dict[str, Any] = {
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


def _load_prompt(hint_platform: Platform | None) -> str:
    base = PROMPT_PATH.read_text(encoding="utf-8").strip()
    if hint_platform is not None:
        return f"{base}\n\nOptional worker hint for platform (verify visually): {hint_platform}"
    return base


async def extract_from_screenshot(
    raw_bytes: bytes,
    hint_platform: Platform | None = None,
    *,
    use_cache: bool = True,
) -> tuple[ExtractedEarning, LogStatus]:
    """Extract an earning draft from a screenshot image in memory."""
    cleaned_bytes, mime_type = await asyncio.to_thread(clean_image, raw_bytes)

    digest = hashlib.sha256(raw_bytes).hexdigest()
    cache_key = f"{digest}:{hint_platform or ''}"
    if use_cache:
        cached = extraction_cache.get(cache_key)
        if cached is not None:
            return cached, "ok"

    prompt = _load_prompt(hint_platform)
    try:
        raw_json = await generate_json(
            prompt=prompt,
            image_bytes=cleaned_bytes,
            mime_type=mime_type,
            response_schema=SCREENSHOT_RESPONSE_SCHEMA,
        )
        draft = normalise_and_validate(
            raw_json,
            hint_platform=hint_platform,
            model=settings.gemini_model,
            prompt_version=PROMPT_VERSION,
        )
        if use_cache:
            extraction_cache.set(cache_key, draft)
        return draft, "ok"
    except GeminiUnavailableError:
        draft = await asyncio.to_thread(
            run_ocr_fallback, cleaned_bytes, hint_platform, PROMPT_VERSION
        )
        return draft, "fallback"
