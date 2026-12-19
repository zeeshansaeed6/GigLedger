"""Pooled insights table (owned in schema 'portal') and read-only view model (unmanaged)."""

from typing import ClassVar

from django.db import models
from django.utils import timezone


class PoolStat(models.Model):
    """Aggregated median hourly pay per (platform, area_code, month); min 10 contributors."""

    platform = models.CharField(max_length=64)
    area_code = models.CharField(max_length=64)
    month = models.DateField()
    median_hourly_inr = models.DecimalField(max_digits=10, decimal_places=2)
    contributors = models.PositiveIntegerField()
    computed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "pool_stats"
        ordering: ClassVar[list[str]] = ["-month", "platform", "area_code"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["platform", "area_code", "month"],
                name="pool_stats_bucket_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(contributors__gte=10),
                name="pool_stats_min_contributors",
            ),
        ]
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["area_code", "month"], name="pool_stats_area_month_idx"),
        ]


class PoolContributorsView(models.Model):
    """Read-only mapping to public.v_pool_contributors (never migrated by Django)."""

    user_id = models.UUIDField(primary_key=True)
    platform = models.CharField(max_length=64)
    area_code = models.CharField(max_length=64, null=True)
    date_from = models.DateField()
    amount_inr = models.DecimalField(max_digits=12, decimal_places=2)
    online_hours = models.DecimalField(max_digits=6, decimal_places=2, null=True)

    class Meta:
        managed = False
        db_table = "v_pool_contributors"
