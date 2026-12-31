import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.test import Client

from insights.jobs import recompute_pool_stats
from insights.models import PoolStat
from insights.queries import POSTGRES_POOL_QUERY, compute_pool_buckets

INTERNAL_HEADERS = {"HTTP_X_INTERNAL_KEY": "change-me"}


def _make_rows(
    count: int,
    *,
    platform: str = "swiggy",
    area_code: str = "hyd-madhapur",
    day: date = date(2026, 12, 10),
    hourly_rates: list[int] | None = None,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for idx in range(count):
        rate = hourly_rates[idx] if hourly_rates else 100 + idx * 10
        rows.append(
            {
                "user_id": uuid.uuid4(),
                "platform": platform,
                "area_code": area_code,
                "date_from": day,
                "amount_inr": Decimal(rate * 5),
                "online_hours": Decimal(5),
            }
        )
    return rows


@pytest.fixture()
def webview_client(settings) -> Client:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    pub = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    settings.JWT_PUBLIC_KEY = pub
    now = datetime.now(UTC)
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "aud": "portal", "iat": now, "exp": now + timedelta(minutes=2)},
        priv,
        algorithm="RS256",
    )
    client = Client()
    client.get(f"/m/enter?t={token}")
    return client


@pytest.mark.django_db
def test_nine_contributors_returns_no_row_and_ten_returns_one(monkeypatch):
    monkeypatch.setattr("insights.queries.fetch_contributor_rows", lambda: _make_rows(9))
    result_9 = recompute_pool_stats()
    assert result_9 == {"rowsWritten": 0, "bucketsSkipped": 1}
    assert PoolStat.objects.count() == 0

    client = Client()
    assert client.get("/internal/insights", **INTERNAL_HEADERS).json() == []

    monkeypatch.setattr(
        "insights.queries.fetch_contributor_rows",
        lambda: _make_rows(10, hourly_rates=[100, 110, 120, 130, 140, 160, 170, 180, 190, 200]),
    )
    result_10 = recompute_pool_stats()
    assert result_10 == {"rowsWritten": 1, "bucketsSkipped": 0}
    assert PoolStat.objects.count() == 1

    items = client.get("/internal/insights", **INTERNAL_HEADERS).json()
    assert items == [
        {
            "platform": "swiggy",
            "area": "hyd-madhapur",
            "month": "2026-12",
            "medianHourlyInr": 150.0,
            "contributors": 10,
        }
    ]


def test_single_worker_many_entries_cannot_dominate_median():
    rows = _make_rows(9, hourly_rates=[100, 101, 102, 103, 104, 105, 106, 107, 108])
    tenth_worker = uuid.uuid4()
    for day_offset in range(28):
        rows.append(
            {
                "user_id": tenth_worker,
                "platform": "swiggy",
                "area_code": "hyd-madhapur",
                "date_from": date(2026, 12, (day_offset % 28) + 1),
                "amount_inr": Decimal(777 * 2),
                "online_hours": Decimal(2),
            }
        )

    buckets, skipped = compute_pool_buckets(rows)
    assert skipped == 0
    assert len(buckets) == 1
    assert buckets[0].contributors == 10
    # Per-worker medians: 100..108 and 777 -> median is (104 + 105) / 2 = 104.50, never 777.
    assert buckets[0].median_hourly_inr == Decimal("104.50")


def test_area_and_platform_casing_and_whitespace_merge_properly():
    # 6 in "Madhapur" + 6 in " madhapur " = 12 distinct workers -> 1 bucket (not hidden).
    area_rows = [
        *_make_rows(6, platform="zomato", area_code="Madhapur", hourly_rates=[120] * 6),
        *_make_rows(6, platform="zomato", area_code=" madhapur ", hourly_rates=[140] * 6),
    ]
    # 10 on "swiggy" (Rs. 100) + 12 on " Swiggy " (Rs. 300) = 22 workers -> 1 merged bucket.
    platform_rows = [
        *_make_rows(10, platform="swiggy", area_code="hyd-a", hourly_rates=[100] * 10),
        *_make_rows(12, platform=" Swiggy ", area_code=" HYD-A ", hourly_rates=[300] * 12),
    ]

    buckets, skipped = compute_pool_buckets([*area_rows, *platform_rows])
    assert skipped == 0
    assert len(buckets) == 2

    by_key = {(b.platform, b.area_code): b for b in buckets}
    assert by_key[("zomato", "madhapur")].contributors == 12
    assert by_key[("zomato", "madhapur")].median_hourly_inr == Decimal("130.00")
    assert by_key[("swiggy", "hyd-a")].contributors == 22
    assert by_key[("swiggy", "hyd-a")].median_hourly_inr == Decimal("300.00")


def test_postgres_query_uses_two_stage_median_and_normalized_grouping():
    sql = POSTGRES_POOL_QUERY.lower()
    assert "with per_worker as" in sql
    assert "lower(btrim(platform))" in sql
    assert "lower(btrim(area_code))" in sql
    assert sql.count("percentile_cont(0.5)") == 2
    assert "order by worker_median" in sql


def test_compute_pool_buckets_counts_distinct_workers_and_bounds():
    same_worker = uuid.uuid4()
    duplicate_rows = [
        {
            "user_id": same_worker,
            "platform": "zomato",
            "area_code": "hyd-gachibowli",
            "date_from": date(2026, 12, 1),
            "amount_inr": Decimal(600),
            "online_hours": Decimal(4),
        }
        for _ in range(12)
    ]
    bad_rows = [
        # Below Rs. 20/hr
        {
            "user_id": uuid.uuid4(),
            "platform": "swiggy",
            "area_code": "hyd-madhapur",
            "date_from": date(2026, 12, 1),
            "amount_inr": Decimal(50),
            "online_hours": Decimal(5),
        },
        # Above Rs. 2000/hr
        {
            "user_id": uuid.uuid4(),
            "platform": "swiggy",
            "area_code": "hyd-madhapur",
            "date_from": date(2026, 12, 1),
            "amount_inr": Decimal(15000),
            "online_hours": Decimal(5),
        },
        # Zero hours and missing area_code
        {
            "user_id": uuid.uuid4(),
            "platform": "swiggy",
            "area_code": "hyd-madhapur",
            "date_from": date(2026, 12, 1),
            "amount_inr": Decimal(500),
            "online_hours": Decimal(0),
        },
        {
            "user_id": uuid.uuid4(),
            "platform": "swiggy",
            "area_code": "  ",
            "date_from": date(2026, 12, 1),
            "amount_inr": Decimal(500),
            "online_hours": Decimal(5),
        },
    ]

    buckets, skipped = compute_pool_buckets([*duplicate_rows, *bad_rows])
    assert buckets == []
    assert skipped == 1


@pytest.mark.django_db
def test_recompute_deletes_stale_buckets_that_drop_below_ten(monkeypatch):
    monkeypatch.setattr("insights.queries.fetch_contributor_rows", lambda: _make_rows(10))
    assert recompute_pool_stats()["rowsWritten"] == 1
    assert PoolStat.objects.count() == 1

    # Drops to 9 contributors -> stale row MUST be removed
    monkeypatch.setattr("insights.queries.fetch_contributor_rows", lambda: _make_rows(9))
    result = recompute_pool_stats()
    assert result == {"rowsWritten": 0, "bucketsSkipped": 1}
    assert PoolStat.objects.count() == 0


@pytest.mark.django_db
def test_internal_insights_auth_filters_and_validation(monkeypatch):
    client = Client()
    assert client.post("/internal/jobs/pool-stats").status_code == 403
    assert client.get("/internal/insights").status_code == 403

    rows = [
        *_make_rows(10, platform="swiggy", area_code="HYD-A", day=date(2026, 12, 5)),
        *_make_rows(10, platform="zomato", area_code="HYD-B", day=date(2026, 11, 5)),
        *_make_rows(10, platform="uber", area_code="HYD-A", day=date(2026, 8, 5)),
    ]
    monkeypatch.setattr("insights.queries.fetch_contributor_rows", lambda: rows)
    job_resp = client.post("/internal/jobs/pool-stats", **INTERNAL_HEADERS)
    assert job_resp.status_code == 200
    assert job_resp.json() == {"rowsWritten": 3, "bucketsSkipped": 0}

    filtered = client.get(
        "/internal/insights?platform=SWIGGY&area=%20HYD-A%20",
        **INTERNAL_HEADERS,
    ).json()
    assert len(filtered) == 1
    assert filtered[0]["platform"] == "swiggy"
    assert filtered[0]["area"] == "hyd-a"
    assert set(filtered[0].keys()) == {
        "platform",
        "area",
        "month",
        "medianHourlyInr",
        "contributors",
    }

    recent = client.get("/internal/insights?months=2", **INTERNAL_HEADERS).json()
    assert {item["month"] for item in recent} == {"2026-12", "2026-11"}

    bad_months = client.get("/internal/insights?months=abc", **INTERNAL_HEADERS)
    assert bad_months.status_code == 422
    assert bad_months.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.django_db
def test_webview_insights_page_and_htmx_filters(webview_client):
    # Empty state first
    empty = webview_client.get("/m/insights")
    assert empty.status_code == 200
    assert "no peer insights match" in empty.content.decode().lower()

    PoolStat.objects.create(
        platform="swiggy",
        area_code="hyd-madhapur",
        month=date(2026, 12, 1),
        median_hourly_inr=Decimal("165.50"),
        contributors=12,
    )
    PoolStat.objects.create(
        platform="zomato",
        area_code="hyd-gachibowli",
        month=date(2026, 11, 1),
        median_hourly_inr=Decimal("140.00"),
        contributors=15,
    )

    page = webview_client.get("/m/insights")
    assert page.status_code == 200
    html = page.content.decode()
    assert "pooled peer insights" in html.lower()
    assert "opted-in workers" in html.lower()
    assert "Rs. 165.50" in html
    assert "Rs. 140.00" in html
    assert "verified income" not in html.lower()

    htmx = webview_client.get(
        "/m/insights?platform=SWIGGY&area=%20Hyd-Madhapur%20&month=2026-12",
        HTTP_HX_REQUEST="true",
    )
    assert htmx.status_code == 200
    partial = htmx.content.decode()
    assert "Rs. 165.50" in partial
    assert "Rs. 140.00" not in partial
    assert "<html" not in partial.lower()
