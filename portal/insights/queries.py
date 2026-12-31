"""Pure pooled insights aggregation and read-only view queries."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from statistics import median
from typing import Any

from django.db import connection

from core.db import run_with_db_retry
from insights.models import PoolContributorsView

MIN_CONTRIBUTORS = 10
MIN_HOURLY_INR = Decimal(20)
MAX_HOURLY_INR = Decimal(2000)
TWO_PLACES = Decimal("0.01")

# Two-stage median: compute each worker's median first, then the median across workers,
# so one worker with many entries cannot expose their exact pay as the bucket median.
POSTGRES_POOL_QUERY = """
WITH per_worker AS (
    SELECT
        lower(btrim(platform)) AS platform,
        lower(btrim(area_code)) AS area_code,
        date_trunc('month', date_from)::date AS month,
        user_id,
        percentile_cont(0.5) WITHIN GROUP (ORDER BY amount_inr / online_hours) AS worker_median
    FROM public.v_pool_contributors
    WHERE
        area_code IS NOT NULL
        AND btrim(area_code) <> ''
        AND platform IS NOT NULL
        AND btrim(platform) <> ''
        AND online_hours IS NOT NULL
        AND online_hours > 0
        AND (amount_inr / online_hours) BETWEEN %s AND %s
    GROUP BY
        lower(btrim(platform)),
        lower(btrim(area_code)),
        date_trunc('month', date_from),
        user_id
)
SELECT
    platform,
    area_code,
    month,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY worker_median) AS median_hourly_inr,
    COUNT(*) AS contributors
FROM per_worker
GROUP BY platform, area_code, month
"""


@dataclass(frozen=True)
class PoolBucket:
    platform: str
    area_code: str
    month: date
    median_hourly_inr: Decimal
    contributors: int


def _round_money(value: Decimal | float) -> Decimal:
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def compute_pool_buckets(rows: Iterable[dict[str, Any]]) -> tuple[list[PoolBucket], int]:
    """Aggregate raw contributor rows into qualifying (>= 10 distinct workers) buckets.

    Normalizes platform and area_code with strip().lower() and computes a two-stage median
    (each worker's median first, then median across workers). Rows with missing area_code,
    missing platform, non-positive hours, or hourly pay outside [MIN_HOURLY_INR, MAX_HOURLY_INR]
    are ignored.
    """
    rates_by_worker: dict[tuple[str, str, date], dict[str, list[Decimal]]] = defaultdict(
        lambda: defaultdict(list)
    )

    for row in rows:
        area_code = (row.get("area_code") or "").strip().lower()
        platform = (row.get("platform") or "").strip().lower()
        online_hours = row.get("online_hours")
        amount_inr = row.get("amount_inr")
        date_from = row.get("date_from")
        user_id = row.get("user_id")

        if not area_code or not platform or not date_from or user_id is None:
            continue
        if online_hours is None or amount_inr is None:
            continue

        hours_dec = Decimal(str(online_hours))
        if hours_dec <= 0:
            continue

        hourly = Decimal(str(amount_inr)) / hours_dec
        if hourly < MIN_HOURLY_INR or hourly > MAX_HOURLY_INR:
            continue

        month = date(date_from.year, date_from.month, 1)
        key = (platform, area_code, month)
        rates_by_worker[key][str(user_id)].append(hourly)

    qualifying: list[PoolBucket] = []
    skipped = 0
    for key, workers in sorted(rates_by_worker.items()):
        worker_medians = [Decimal(str(median(rates))) for rates in workers.values()]
        contributors = len(worker_medians)
        if contributors < MIN_CONTRIBUTORS:
            skipped += 1
            continue
        platform, area_code, month = key
        qualifying.append(
            PoolBucket(
                platform=platform,
                area_code=area_code,
                month=month,
                median_hourly_inr=_round_money(median(worker_medians)),
                contributors=contributors,
            )
        )
    return qualifying, skipped


def _fetch_buckets_postgres() -> tuple[list[PoolBucket], int]:
    with connection.cursor() as cursor:
        cursor.execute(POSTGRES_POOL_QUERY, [MIN_HOURLY_INR, MAX_HOURLY_INR])
        rows = cursor.fetchall()

    qualifying: list[PoolBucket] = []
    skipped = 0
    for platform, area_code, month, median_hourly, contributors in rows:
        count = int(contributors)
        if count < MIN_CONTRIBUTORS:
            skipped += 1
            continue
        qualifying.append(
            PoolBucket(
                platform=str(platform).strip().lower(),
                area_code=str(area_code).strip().lower(),
                month=month,
                median_hourly_inr=_round_money(median_hourly),
                contributors=count,
            )
        )
    return qualifying, skipped


def fetch_contributor_rows() -> list[dict[str, Any]]:
    """Read v_pool_contributors via .values() (never .get() or .in_bulk())."""
    return list(
        PoolContributorsView.objects.values(
            "user_id",
            "platform",
            "area_code",
            "date_from",
            "amount_inr",
            "online_hours",
        )
    )


def fetch_computed_buckets() -> tuple[list[PoolBucket], int]:
    """Compute buckets using native Postgres percentile_cont or pure Python fallback."""

    def _run() -> tuple[list[PoolBucket], int]:
        if connection.vendor == "postgresql":
            return _fetch_buckets_postgres()
        return compute_pool_buckets(fetch_contributor_rows())

    return run_with_db_retry(_run)
