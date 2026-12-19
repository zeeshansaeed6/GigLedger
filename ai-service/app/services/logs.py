"""Metadata-only logging for AI extraction and appeal calls."""

import asyncio
import logging
import time
from typing import Literal

from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.db import ExtractionLog, get_session_factory

logger = logging.getLogger(__name__)

LogKind = Literal["screenshot", "notification", "appeal"]
LogStatus = Literal["ok", "fallback", "error", "stub"]


def record_extraction_log_sync(
    kind: LogKind,
    model: str,
    prompt_version: str,
    started_monotonic: float,
    status: LogStatus = "ok",
) -> bool:
    """Write a metadata-only row to ai.extraction_logs, retrying once on cold start."""
    factory = get_session_factory()
    if factory is None:
        return False

    latency_ms = max(0, int((time.monotonic() - started_monotonic) * 1000))

    for attempt in range(2):
        try:
            with factory() as session:
                session.add(
                    ExtractionLog(
                        kind=kind,
                        model=model,
                        prompt_version=prompt_version,
                        latency_ms=latency_ms,
                        status=status,
                    )
                )
                session.commit()
            return True
        except OperationalError as exc:
            if attempt == 0:
                continue
            logger.warning("Failed to record extraction_log after retry: %s", type(exc).__name__)
        except SQLAlchemyError as exc:
            logger.warning("Failed to record extraction_log: %s", type(exc).__name__)
            return False

    return False


async def record_extraction_log(
    kind: LogKind,
    model: str,
    prompt_version: str,
    started_monotonic: float,
    status: LogStatus = "ok",
) -> bool:
    """Async wrapper for recording metadata logs without blocking the event loop."""
    return await asyncio.to_thread(
        record_extraction_log_sync,
        kind,
        model,
        prompt_version,
        started_monotonic,
        status,
    )
