"""Statement table (owned in schema 'portal') and read-only view models (unmanaged)."""

import uuid
from typing import ClassVar

from django.db import models


class Statement(models.Model):
    """Generated self-reported income statement stored with exact PDF bytes and SHA-256 hash."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.UUIDField(db_index=True)
    date_from = models.DateField()
    date_to = models.DateField()
    snapshot = models.JSONField()
    pdf = models.BinaryField()
    pdf_sha256 = models.CharField(max_length=64)
    verify_code = models.CharField(max_length=32, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "statements"
        ordering: ClassVar[list[str]] = ["-created_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=models.Q(date_to__gte=models.F("date_from")),
                name="statements_date_range_valid",
            ),
        ]
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["user_id", "-created_at"], name="statements_user_created_idx"),
        ]

    @property
    def is_revoked(self) -> bool:
        return self.revoked_at is not None


class EarningsConfirmedView(models.Model):
    """Read-only mapping to public.v_earnings_confirmed (never migrated by Django)."""

    id = models.UUIDField(primary_key=True)
    user_id = models.UUIDField()
    platform = models.CharField(max_length=64)
    period_type = models.CharField(max_length=32)
    date_from = models.DateField()
    date_to = models.DateField()
    amount_inr = models.DecimalField(max_digits=12, decimal_places=2)
    trips = models.IntegerField(null=True)
    online_hours = models.DecimalField(max_digits=6, decimal_places=2, null=True)
    incentives_inr = models.DecimalField(max_digits=12, decimal_places=2, null=True)

    class Meta:
        managed = False
        db_table = "v_earnings_confirmed"


class ExpensesView(models.Model):
    """Read-only mapping to public.v_expenses (never migrated by Django)."""

    id = models.UUIDField(primary_key=True)
    user_id = models.UUIDField()
    category = models.CharField(max_length=64)
    amount_inr = models.DecimalField(max_digits=12, decimal_places=2)
    spent_on = models.DateField()

    class Meta:
        managed = False
        db_table = "v_expenses"
