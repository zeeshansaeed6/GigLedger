"""Google Gen AI (Gemini) client with total time-budget and retry handling."""

import asyncio
import json
import logging
import time
from typing import Any

from google import genai
from google.genai import types

from app.config import settings

logger = logging.getLogger(__name__)


class GeminiUnavailableError(Exception):
    """Raised when Gemini is unconfigured, times out, or fails after retry."""


def _call_gemini_sync(
    prompt: str,
    image_bytes: bytes | None = None,
    mime_type: str = "image/jpeg",
    response_schema: dict[str, Any] | None = None,
    timeout_sec: float = 11.0,
) -> dict[str, Any]:
    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(timeout=int(max(1.0, timeout_sec) * 1000)),
    )
    contents: list[Any] = [prompt]
    if image_bytes is not None:
        contents.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type))

    config_kwargs: dict[str, Any] = {
        "temperature": 0.1,
        "response_mime_type": "application/json",
    }
    if response_schema is not None:
        config_kwargs["response_schema"] = response_schema

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=contents,
        config=types.GenerateContentConfig(**config_kwargs),
    )
    text = response.text or ""
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise TypeError("Gemini response JSON is not an object")
    return parsed


async def generate_json(
    prompt: str,
    image_bytes: bytes | None = None,
    mime_type: str = "image/jpeg",
    response_schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Call Gemini within a single total time budget, retrying only if time remains."""
    if not settings.gemini_api_key or not settings.gemini_model:
        raise GeminiUnavailableError("Gemini API key or model is not configured")

    deadline = time.monotonic() + float(settings.request_timeout_sec)
    last_exc: Exception | None = None

    for attempt in range(2):
        remaining = deadline - time.monotonic()
        if remaining <= 0 or (attempt == 1 and remaining <= 1.0):
            break
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(
                    _call_gemini_sync,
                    prompt,
                    image_bytes,
                    mime_type,
                    response_schema,
                    remaining,
                ),
                timeout=remaining,
            )
        except Exception as exc:  # noqa: BLE001 - retry once if budget remains
            last_exc = exc
            if attempt == 0:
                continue
            logger.warning("Gemini call failed after retry: %s", type(exc).__name__)

    raise GeminiUnavailableError("Gemini extraction failed") from last_exc
