import uuid
from datetime import date
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.migrations.loader import MigrationLoader
from django.utils import timezone

from insights.models import PoolContributorsView, PoolStat
from statements.models import EarningsConfirmedView, ExpensesView, Statement


def test_view_models_are_unmanaged_with_exact_names():
    expected = [
        (EarningsConfirmedView, "v_earnings_confirmed"),
        (ExpensesView, "v_expenses"),
        (PoolContributorsView, "v_pool_contributors"),
    ]
    for model, table_name in expected:
        assert model._meta.managed is False
        assert model._meta.db_table == table_name


def test_initial_migrations_only_create_portal_tables():
    loader = MigrationLoader(None, ignore_no_migrations=True)
    stmt_migration = loader.get_migration("statements", "0001_initial")
    ins_migration = loader.get_migration("insights", "0001_initial")

    stmt_models = {
        op.name for op in stmt_migration.operations if op.__class__.__name__ == "CreateModel"
    }
    ins_models = {
        op.name for op in ins_migration.operations if op.__class__.__name__ == "CreateModel"
    }

    assert stmt_models == {"Statement"}
    assert ins_models == {"PoolStat"}


def test_view_model_migrations_are_unmanaged():
    loader = MigrationLoader(None, ignore_no_migrations=True)
    stmt_views = loader.get_migration("statements", "0002_earningsconfirmedview_expensesview")
    ins_views = loader.get_migration("insights", "0002_poolcontributorsview")

    for op in [*stmt_views.operations, *ins_views.operations]:
        assert op.__class__.__name__ == "CreateModel"
        assert op.options.get("managed") is False

    assert {op.name for op in stmt_views.operations} == {"EarningsConfirmedView", "ExpensesView"}
    assert {op.name for op in ins_views.operations} == {"PoolContributorsView"}


@pytest.mark.django_db
def test_migrations_match_models():
    call_command("makemigrations", check=True, dry_run=True)


@pytest.mark.django_db
def test_statement_creation_and_date_constraint():
    user_id = uuid.uuid4()
    stmt = Statement.objects.create(
        user_id=user_id,
        date_from=date(2026, 12, 1),
        date_to=date(2026, 12, 31),
        snapshot={"entriesCount": 1},
        pdf=b"%PDF-1.4 test",
        pdf_sha256="a" * 64,
        verify_code="VERIFY123456",
    )
    assert stmt.is_revoked is False
    stmt.revoked_at = timezone.now()
    stmt.save(update_fields=["revoked_at"])
    stmt.refresh_from_db()
    assert stmt.is_revoked is True

    with pytest.raises(IntegrityError), transaction.atomic():
        Statement.objects.create(
            user_id=user_id,
            date_from=date(2026, 12, 31),
            date_to=date(2026, 12, 1),
            snapshot={},
            pdf=b"%PDF-1.4 bad",
            pdf_sha256="b" * 64,
            verify_code="VERIFYBAD123",
        )


@pytest.mark.django_db
def test_pool_stat_enforces_ten_contributor_rule_and_uniqueness():
    stat = PoolStat.objects.create(
        platform="swiggy",
        area_code="HYD-MADHAPUR",
        month=date(2026, 12, 1),
        median_hourly_inr=Decimal("165.50"),
        contributors=10,
    )
    assert stat.contributors == 10

    with pytest.raises(IntegrityError), transaction.atomic():
        PoolStat.objects.create(
            platform="zomato",
            area_code="HYD-MADHAPUR",
            month=date(2026, 12, 1),
            median_hourly_inr=Decimal("150.00"),
            contributors=9,
        )

    with pytest.raises(IntegrityError), transaction.atomic():
        PoolStat.objects.create(
            platform="swiggy",
            area_code="HYD-MADHAPUR",
            month=date(2026, 12, 1),
            median_hourly_inr=Decimal("170.00"),
            contributors=12,
        )
