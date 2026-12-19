"""Metadata-only logging for AI extraction and appeal calls."""

import logging
import time
from typing import Literal

from fastapi import BackgroundTasks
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


def _safe_record_extraction_log(
    kind: LogKind,
    model: str,
    prompt_version: str,
    started_monotonic: float,
    status: LogStatus,
) -> None:
    try:
        record_extraction_log_sync(kind, model, prompt_version, started_monotonic, status)
    except Exception as exc:  # noqa: BLE001 - background logging must never raise
        logger.warning("Unexpected error recording extraction_log: %s", type(exc).__name__)


def schedule_extraction_log(
    background_tasks: BackgroundTasks,
    kind: LogKind,
    model: str,
    prompt_version: str,
    started_monotonic: float,
    status: LogStatus = "ok",
) -> None:
    """Schedule metadata logging after the HTTP response is sent."""
    background_tasks.add_task(
        _safe_record_extraction_log,
        kind,
        model,
        prompt_version,
        started_monotonic,
        status,
    )
