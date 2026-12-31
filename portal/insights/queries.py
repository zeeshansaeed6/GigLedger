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

POSTGRES_POOL_QUERY = """
SELECT
    platform,
    area_code,
    date_trunc('month', date_from)::date AS month,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY amount_inr / online_hours) AS median_hourly_inr,
    COUNT(DISTINCT user_id) AS contributors
FROM public.v_pool_contributors
WHERE
    area_code IS NOT NULL
    AND btrim(area_code) <> ''
    AND online_hours IS NOT NULL
    AND online_hours > 0
    AND (amount_inr / online_hours) BETWEEN %s AND %s
GROUP BY platform, area_code, date_trunc('month', date_from)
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

    Returns (qualifying_buckets, buckets_skipped). Rows with missing area_code, non-positive
    hours, or hourly pay outside [MIN_HOURLY_INR, MAX_HOURLY_INR] are ignored.
    """
    rates_by_bucket: dict[tuple[str, str, date], list[Decimal]] = defaultdict(list)
    users_by_bucket: dict[tuple[str, str, date], set[str]] = defaultdict(set)

    for row in rows:
        area_code = (row.get("area_code") or "").strip()
        online_hours = row.get("online_hours")
        amount_inr = row.get("amount_inr")
        date_from = row.get("date_from")
        platform = (row.get("platform") or "").strip().lower()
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
        rates_by_bucket[key].append(hourly)
        users_by_bucket[key].add(str(user_id))

    qualifying: list[PoolBucket] = []
    skipped = 0
    for key, rates in sorted(rates_by_bucket.items()):
        contributors = len(users_by_bucket[key])
        if contributors < MIN_CONTRIBUTORS:
            skipped += 1
            continue
        platform, area_code, month = key
        qualifying.append(
            PoolBucket(
                platform=platform,
                area_code=area_code,
                month=month,
                median_hourly_inr=_round_money(median(rates)),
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
                area_code=str(area_code).strip(),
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
