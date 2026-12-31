"""Nightly pooled-insights recompute job."""

from django.db import transaction
from django.utils import timezone

from insights.models import PoolStat
from insights.queries import MIN_CONTRIBUTORS, fetch_computed_buckets


def recompute_pool_stats() -> dict[str, int]:
    """Recompute pool_stats atomically, storing only >= 10 contributor buckets.

    Any previously stored bucket whose contributor count dropped below 10 (or is no longer
    produced) is deleted so stale numbers are never served.
    """
    buckets, buckets_skipped = fetch_computed_buckets()
    now = timezone.now()

    with transaction.atomic():
        kept_keys: set[tuple[str, str, object]] = set()
        for bucket in buckets:
            if bucket.contributors < MIN_CONTRIBUTORS:
                buckets_skipped += 1
                continue
            PoolStat.objects.update_or_create(
                platform=bucket.platform,
                area_code=bucket.area_code,
                month=bucket.month,
                defaults={
                    "median_hourly_inr": bucket.median_hourly_inr,
                    "contributors": bucket.contributors,
                    "computed_at": now,
                },
            )
            kept_keys.add((bucket.platform, bucket.area_code, bucket.month))

        stale_ids = [
            row["id"]
            for row in PoolStat.objects.values("id", "platform", "area_code", "month")
            if (row["platform"], row["area_code"], row["month"]) not in kept_keys
        ]
        if stale_ids:
            PoolStat.objects.filter(id__in=stale_ids).delete()

    return {
        "rowsWritten": len(kept_keys),
        "bucketsSkipped": buckets_skipped,
    }
