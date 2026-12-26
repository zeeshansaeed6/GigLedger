import uuid
from datetime import date
from decimal import Decimal

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from statements.calc import EarningRow, ExpenseRow
from statements.digest import pdf_digest
from statements.models import Statement
from statements.service import MAX_WORKER_FIELD_LENGTH
from statements.views import MAX_STATEMENTS_LIST

INTERNAL_HEADERS = {"HTTP_X_INTERNAL_KEY": "change-me"}


def _sample_rows():
    earnings = [
        EarningRow(
            platform="swiggy",
            date_from=date(2026, 12, 1),
            date_to=date(2026, 12, 15),
            amount_inr=Decimal("25100.00"),
            trips=380,
            online_hours=Decimal("100.00"),
        ),
    ]
    expenses = [
        ExpenseRow(category="fuel", amount_inr=Decimal("5100.00"), spent_on=date(2026, 12, 10)),
    ]
    return earnings, expenses


@pytest.mark.django_db
def test_internal_endpoints_require_internal_key():
    client = Client()
    uid = str(uuid.uuid4())
    sid = str(uuid.uuid4())

    assert client.post("/internal/statements", content_type="application/json").status_code == 403
    assert client.get(f"/internal/statements?userId={uid}").status_code == 403
    assert client.get(f"/internal/statements/{sid}/pdf?userId={uid}").status_code == 403


@pytest.mark.django_db
def test_create_list_and_stream_statement_pdf(monkeypatch):
    monkeypatch.setattr("statements.service.fetch_rows_for_user", lambda *_a: _sample_rows())
    client = Client()
    user_id = str(uuid.uuid4())

    create_resp = client.post(
        "/internal/statements",
        data={
            "userId": user_id,
            "from": "2026-12-01",
            "to": "2026-12-31",
            "worker": {"name": "Ravi Kumar", "phoneLast4": "9876544821", "city": "Hyderabad"},
        },
        content_type="application/json",
        **INTERNAL_HEADERS,
    )
    assert create_resp.status_code == 201
    body = create_resp.json()
    assert set(body.keys()) == {"statementId", "verifyCode", "pdfSha256"}

    stmt = Statement.objects.get(id=body["statementId"])
    assert stmt.snapshot["worker"] == {
        "name": "Ravi K.",
        "phoneLast4": "4821",
        "city": "Hyderabad",
    }
    assert pdf_digest(bytes(stmt.pdf)) == body["pdfSha256"]

    list_resp = client.get(f"/internal/statements?userId={user_id}", **INTERNAL_HEADERS)
    assert list_resp.status_code == 200
    items = list_resp.json()["items"]
    assert len(items) == 1
    assert items[0]["statementId"] == body["statementId"]

    pdf_resp = client.get(
        f"/internal/statements/{body['statementId']}/pdf?userId={user_id}",
        **INTERNAL_HEADERS,
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp["Content-Type"] == "application/pdf"
    assert pdf_resp["X-Content-Type-Options"] == "nosniff"
    assert pdf_resp.content == bytes(stmt.pdf)


@pytest.mark.django_db
def test_create_statement_without_worker_metadata(monkeypatch):
    monkeypatch.setattr("statements.service.fetch_rows_for_user", lambda *_a: _sample_rows())
    client = Client()
    user_id = str(uuid.uuid4())

    resp = client.post(
        "/internal/statements",
        data={"userId": user_id, "from": "2026-12-01", "to": "2026-12-31"},
        content_type="application/json",
        **INTERNAL_HEADERS,
    )
    assert resp.status_code == 201
    stmt = Statement.objects.get(id=resp.json()["statementId"])
    assert stmt.snapshot["worker"] == {
        "name": "GigLedger Worker",
        "phoneLast4": None,
        "city": None,
    }


@pytest.mark.django_db
def test_ownership_check_blocks_cross_user_access(monkeypatch):
    monkeypatch.setattr("statements.service.fetch_rows_for_user", lambda *_a: _sample_rows())
    client = Client()
    user_a = str(uuid.uuid4())
    user_b = str(uuid.uuid4())

    created = client.post(
        "/internal/statements",
        data={"userId": user_a, "from": "2026-12-01", "to": "2026-12-31"},
        content_type="application/json",
        **INTERNAL_HEADERS,
    ).json()

    list_b = client.get(f"/internal/statements?userId={user_b}", **INTERNAL_HEADERS)
    assert list_b.status_code == 200
    assert list_b.json()["items"] == []

    pdf_b = client.get(
        f"/internal/statements/{created['statementId']}/pdf?userId={user_b}",
        **INTERNAL_HEADERS,
    )
    assert pdf_b.status_code == 404
    assert pdf_b.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.django_db
def test_validation_and_empty_earnings_errors(monkeypatch):
    client = Client()
    user_id = str(uuid.uuid4())

    bad_uuid = client.get("/internal/statements?userId=not-a-uuid", **INTERNAL_HEADERS)
    assert bad_uuid.status_code == 422
    assert bad_uuid.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_date = client.post(
        "/internal/statements",
        data={"userId": user_id, "from": "31-12-2026", "to": "2026-12-31"},
        content_type="application/json",
        **INTERNAL_HEADERS,
    )
    assert bad_date.status_code == 422
    assert bad_date.json()["error"]["code"] == "VALIDATION_ERROR"

    monkeypatch.setattr("statements.service.fetch_rows_for_user", lambda *_a: ([], []))
    empty = client.post(
        "/internal/statements",
        data={"userId": user_id, "from": "2026-12-01", "to": "2026-12-31"},
        content_type="application/json",
        **INTERNAL_HEADERS,
    )
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "NO_EARNINGS"


@pytest.mark.django_db
def test_list_statements_defers_heavy_columns_and_caps_at_50():
    user_id = uuid.uuid4()
    total_rows = MAX_STATEMENTS_LIST + 5
    Statement.objects.bulk_create(
        [
            Statement(
                id=uuid.uuid4(),
                user_id=user_id,
                date_from=date(2026, 12, 1),
                date_to=date(2026, 12, 31),
                snapshot={"entriesCount": idx},
                pdf=b"%PDF-1.4 stub",
                pdf_sha256="a" * 64,
                verify_code=f"CODE{idx:08d}",
            )
            for idx in range(total_rows)
        ]
    )

    client = Client()
    with CaptureQueriesContext(connection) as queries:
        resp = client.get(f"/internal/statements?userId={user_id}", **INTERNAL_HEADERS)

    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == MAX_STATEMENTS_LIST
    for item in items:
        assert "pdf" not in item
        assert "snapshot" not in item

    select_sql = " ".join(q["sql"] for q in queries)
    assert '"pdf"' not in select_sql
    assert '"snapshot"' not in select_sql


@pytest.mark.django_db
def test_revoked_statement_shows_revoked_at_and_still_serves_pdf():
    user_id = uuid.uuid4()
    revoked_at = timezone.now()
    stmt = Statement.objects.create(
        user_id=user_id,
        date_from=date(2026, 12, 1),
        date_to=date(2026, 12, 31),
        snapshot={"entriesCount": 1},
        pdf=b"%PDF-1.4 original",
        pdf_sha256=pdf_digest(b"%PDF-1.4 original"),
        verify_code="REVOKED12345",
        revoked_at=revoked_at,
    )

    client = Client()
    items = client.get(f"/internal/statements?userId={user_id}", **INTERNAL_HEADERS).json()["items"]
    assert len(items) == 1
    assert items[0]["revokedAt"] is not None

    pdf_resp = client.get(
        f"/internal/statements/{stmt.id}/pdf?userId={user_id}",
        **INTERNAL_HEADERS,
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.content == b"%PDF-1.4 original"


@pytest.mark.django_db
def test_worker_name_and_city_are_length_bounded(monkeypatch):
    monkeypatch.setattr("statements.service.fetch_rows_for_user", lambda *_a: _sample_rows())
    client = Client()
    user_id = str(uuid.uuid4())
    long_name = "A" * 150
    long_city = "H" * 150

    resp = client.post(
        "/internal/statements",
        data={
            "userId": user_id,
            "from": "2026-12-01",
            "to": "2026-12-31",
            "worker": {"name": long_name, "city": long_city},
        },
        content_type="application/json",
        **INTERNAL_HEADERS,
    )
    assert resp.status_code == 201
    stmt = Statement.objects.get(id=resp.json()["statementId"])
    assert len(stmt.snapshot["worker"]["name"]) <= MAX_WORKER_FIELD_LENGTH
    assert len(stmt.snapshot["worker"]["city"]) == MAX_WORKER_FIELD_LENGTH
