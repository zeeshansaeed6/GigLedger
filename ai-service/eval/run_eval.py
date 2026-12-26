"""Golden-set accuracy runner.

Offline mode (`--mode offline`) runs `normalise_and_validate` against hand-written
`saved_outputs/` to test normalisation and validation rules in CI. It does NOT
measure Gemini model accuracy, prompt-injection resistance, or real latency.
Live mode (`--mode live`) calls `extract_from_screenshot` with `use_cache=False`
to measure end-to-end Gemini accuracy, prompt-injection resistance, and latency.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import sys
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

AI_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(AI_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_ROOT))

from app.schemas import ExtractedEarning
from app.services.cache import extraction_cache
from app.services.extractor import extract_from_screenshot
from app.services.validators import normalise_and_validate

logger = logging.getLogger(__name__)

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
EVAL_FIELDS = (
    "platform",
    "periodType",
    "dateFrom",
    "dateTo",
    "amountInr",
    "trips",
    "onlineHours",
    "incentivesInr",
)
REQUIRED_FIELDS = ("platform", "dateFrom", "amountInr")


@dataclass
class EvalReport:
    total: int
    errors: int
    field_accuracy: dict[str, float]
    required_accuracy: float
    wrong_but_confident_amount: int
    avg_latency_ms: float
    p95_latency_ms: float


def _values_match(field: str, actual: Any, expected: Any) -> bool:
    if isinstance(actual, date):
        actual = actual.isoformat()
    if actual is None and expected is None:
        return True
    if actual is None or expected is None:
        return False
    if field in {"amountInr", "onlineHours", "incentivesInr"}:
        return math.isclose(float(actual), float(expected), abs_tol=0.01)
    return actual == expected


def _compute_report(
    results: list[tuple[ExtractedEarning, dict[str, Any], float]],
    errors: int = 0,
) -> EvalReport:
    total = len(results)
    if total == 0:
        raise ValueError("No golden test cases found")

    field_hits = dict.fromkeys(EVAL_FIELDS, 0)
    required_hits = 0
    required_total = total * len(REQUIRED_FIELDS)
    wrong_confident = 0
    latencies: list[float] = []

    for pred, exp, latency_ms in results:
        latencies.append(latency_ms)
        pred_dict = pred.model_dump()
        for field in EVAL_FIELDS:
            if _values_match(field, pred_dict.get(field), exp.get(field)):
                field_hits[field] += 1
                if field in REQUIRED_FIELDS:
                    required_hits += 1

        if (
            not _values_match("amountInr", pred.amountInr, exp.get("amountInr"))
            and pred.confidence.get("amountInr", 0.0) > 0.9
        ):
            wrong_confident += 1

    sorted_lat = sorted(latencies)
    p95_idx = min(total - 1, math.ceil(0.95 * total) - 1)
    return EvalReport(
        total=total,
        errors=errors,
        field_accuracy={f: round(field_hits[f] / total, 4) for f in EVAL_FIELDS},
        required_accuracy=round(required_hits / required_total, 4),
        wrong_but_confident_amount=wrong_confident,
        avg_latency_ms=round(sum(latencies) / total, 2),
        p95_latency_ms=round(sorted_lat[p95_idx], 2),
    )


def evaluate_offline(
    golden_dir: Path = GOLDEN_DIR,
    today: date = date(2026, 12, 26),
) -> EvalReport:
    """Test normalisation and validation against hand-written saved_outputs/ (not Gemini)."""
    expected_dir = golden_dir / "expected"
    saved_dir = golden_dir / "saved_outputs"
    results: list[tuple[ExtractedEarning, dict[str, Any], float]] = []

    for exp_path in sorted(expected_dir.glob("*.json")):
        saved_path = saved_dir / exp_path.name
        if not saved_path.exists():
            continue
        exp = json.loads(exp_path.read_text(encoding="utf-8"))
        saved = json.loads(saved_path.read_text(encoding="utf-8"))
        latency_ms = float(saved.get("latencyMs", 0.0))
        pred = normalise_and_validate(
            saved,
            model="offline-eval",
            prompt_version="screenshot_v1",
            today=today,
        )
        results.append((pred, exp, latency_ms))

    return _compute_report(results, errors=0)


async def evaluate_live(golden_dir: Path = GOLDEN_DIR) -> EvalReport:
    """Evaluate live Gemini extraction on golden images, bypassing cache and continuing on errors."""
    extraction_cache.clear()
    expected_dir = golden_dir / "expected"
    images_dir = golden_dir / "images"
    results: list[tuple[ExtractedEarning, dict[str, Any], float]] = []
    errors = 0

    for exp_path in sorted(expected_dir.glob("*.json")):
        img_path = images_dir / f"{exp_path.stem}.png"
        if not img_path.exists():
            continue
        exp = json.loads(exp_path.read_text(encoding="utf-8"))
        started = time.monotonic()
        try:
            pred, _status = await extract_from_screenshot(img_path.read_bytes(), use_cache=False)
        except Exception as exc:  # noqa: BLE001 - continue eval report on per-case errors
            errors += 1
            logger.warning("Live eval error on %s: %s", exp_path.stem, type(exc).__name__)
            pred = ExtractedEarning(model="error", promptVersion="screenshot_v1")
        latency_ms = (time.monotonic() - started) * 1000.0
        results.append((pred, exp, latency_ms))

    return _compute_report(results, errors=errors)


def _format_report(report: EvalReport, mode: str) -> str:
    note = (
        " (normalisation/validation only; synthetic saved_outputs)"
        if mode == "offline"
        else " (live Gemini, cache bypassed)"
    )
    lines = [
        f"Golden Set Evaluation ({mode}{note}) - {report.total} cases, {report.errors} errors",
        f"Required-field accuracy: {report.required_accuracy * 100:.2f}%",
        f"Wrong-but-confident (>0.9) on amountInr: {report.wrong_but_confident_amount}",
        f"Latency avg={report.avg_latency_ms:.1f}ms, p95={report.p95_latency_ms:.1f}ms",
        "Per-field accuracy:",
    ]
    for field, acc in report.field_accuracy.items():
        lines.append(f"  - {field}: {acc * 100:.2f}%")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run GigLedger golden-set evaluation.")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--min-required-accuracy", type=float, default=0.85)
    args = parser.parse_args()

    report = evaluate_offline() if args.mode == "offline" else asyncio.run(evaluate_live())
    print(_format_report(report, args.mode))

    if report.required_accuracy < args.min_required_accuracy:
        return 1
    if report.wrong_but_confident_amount > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
