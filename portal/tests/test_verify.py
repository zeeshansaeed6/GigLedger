import uuid
from datetime import date
from decimal import Decimal

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext

from core.rate_limit import get_client_ip
from statements.calc import EarningRow, ExpenseRow
from statements.models import Statement
from statements.pdf import DISCLAIMER_TEXT
from statements.service import create_statement_for_user
from statements.verify_views import MAX_UPLOAD_BYTES, VERIFY_RATE_LIMIT

INTERNAL_HEADERS = {"HTTP_X_INTERNAL_KEY": "change-me"}


@pytest.fixture(autouse=True)
def _clear_rate_limit_cache():
    cache.clear()
    yield
    cache.clear()


def _sample_rows():
    return (
        [
            EarningRow(
                platform="swiggy",
                date_from=date(2026, 12, 1),
                date_to=date(2026, 12, 15),
                amount_inr=Decimal("25100.00"),
                trips=380,
                online_hours=Decimal("100.00"),
            )
        ],
        [ExpenseRow(category="fuel", amount_inr=Decimal("5100.00"), spent_on=date(2026, 12, 10))],
    )


def _create_statement(monkeypatch) -> Statement:
    monkeypatch.setattr("statements.service.fetch_rows_for_user", lambda *_a: _sample_rows())
    return create_statement_for_user(
        user_id=uuid.uuid4(),
        date_from=date(2026, 12, 1),
        date_to=date(2026, 12, 31),
        worker={"name": "Ravi Kumar", "phoneLast4": "9876544821", "city": "Hyderabad"},
    )


@pytest.mark.django_db
def test_tamper_test_exact_pdf_matches_and_one_flipped_byte_fails(monkeypatch):
    stmt = _create_statement(monkeypatch)
    original_pdf = bytes(stmt.pdf)
    client = Client()

    exact_file = SimpleUploadedFile("statement.pdf", original_pdf, content_type="application/pdf")
    match_resp = client.post(f"/verify/{stmt.verify_code}/check", {"file": exact_file})
    assert match_resp.status_code == 200
    assert "result: matches" in match_resp.content.decode().lower()
    assert "result: does not match" not in match_resp.content.decode().lower()

    tampered = bytearray(original_pdf)
    tampered[len(tampered) // 2] ^= 0x01
    tampered_file = SimpleUploadedFile(
        "tampered.pdf",
        bytes(tampered),
        content_type="application/pdf",
    )
    mismatch_resp = client.post(f"/verify/{stmt.verify_code}/check", {"file": tampered_file})
    assert mismatch_resp.status_code == 200
    assert "result: does not match" in mismatch_resp.content.decode().lower()


@pytest.mark.django_db
def test_verify_page_hides_pii_sets_headers_and_defers_pdf(monkeypatch):
    stmt = _create_statement(monkeypatch)
    client = Client()

    with CaptureQueriesContext(connection) as queries:
        resp = client.get(f"/verify/{stmt.verify_code}")

    assert resp.status_code == 200
    html = resp.content.decode()
    assert "Ravi K." in html
    assert "Hyderabad" in html
    assert DISCLAIMER_TEXT in html
    assert "Kumar" not in html
    assert "9876544821" not in html
    assert "4821" not in html
    assert "verified income" not in html.lower()

    assert resp["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in resp["Content-Security-Policy"]
    assert resp["Referrer-Policy"] == "same-origin"
    assert resp["Cache-Control"] == "no-store"

    select_sql = " ".join(q["sql"] for q in queries)
    assert '"pdf"' not in select_sql


@pytest.mark.django_db
def test_revoke_endpoint_and_withdrawn_verify_behavior(monkeypatch):
    stmt = _create_statement(monkeypatch)
    other_user = str(uuid.uuid4())
    client = Client()

    # Requires internal key and matching owner
    assert client.post(f"/internal/statements/{stmt.id}/revoke").status_code == 403
    wrong_owner = client.post(
        f"/internal/statements/{stmt.id}/revoke",
        data={"userId": other_user},
        content_type="application/json",
        **INTERNAL_HEADERS,
    )
    assert wrong_owner.status_code == 404

    revoke_resp = client.post(
        f"/internal/statements/{stmt.id}/revoke",
        data={"userId": str(stmt.user_id)},
        content_type="application/json",
        **INTERNAL_HEADERS,
    )
    assert revoke_resp.status_code == 200
    first_revoked_at = revoke_resp.json()["revokedAt"]

    # Idempotent retry keeps the original timestamp
    retry_resp = client.post(
        f"/internal/statements/{stmt.id}/revoke",
        data={"userId": str(stmt.user_id)},
        content_type="application/json",
        **INTERNAL_HEADERS,
    )
    assert retry_resp.status_code == 200
    assert retry_resp.json()["revokedAt"] == first_revoked_at

    detail = client.get(f"/verify/{stmt.verify_code}")
    assert detail.status_code == 200
    assert "This statement has been withdrawn by the worker" in detail.content.decode()

    exact_file = SimpleUploadedFile(
        "statement.pdf",
        bytes(stmt.pdf),
        content_type="application/pdf",
    )
    check = client.post(f"/verify/{stmt.verify_code}/check", {"file": exact_file})
    assert check.status_code == 200
    assert "result: not valid" in check.content.decode().lower()


@pytest.mark.django_db
def test_verify_check_upload_errors_non_htmx(monkeypatch):
    stmt = _create_statement(monkeypatch)
    client = Client()

    assert client.get("/verify/DOES_NOT_EXIST").status_code == 404

    missing = client.post(f"/verify/{stmt.verify_code}/check")
    assert missing.status_code == 400
    assert "choose a pdf" in missing.content.decode().lower()

    oversized = SimpleUploadedFile(
        "huge.pdf",
        b"0" * (MAX_UPLOAD_BYTES + 1),
        content_type="application/pdf",
    )
    too_big = client.post(f"/verify/{stmt.verify_code}/check", {"file": oversized})
    assert too_big.status_code == 413
    assert "5 mb" in too_big.content.decode().lower()


@pytest.mark.django_db
def test_verify_check_htmx_returns_swappable_200_partials(monkeypatch):
    stmt = _create_statement(monkeypatch)
    client = Client()

    exact_file = SimpleUploadedFile(
        "statement.pdf",
        bytes(stmt.pdf),
        content_type="application/pdf",
    )
    ok = client.post(
        f"/verify/{stmt.verify_code}/check",
        {"file": exact_file},
        HTTP_HX_REQUEST="true",
    )
    assert ok.status_code == 200
    assert "result: matches" in ok.content.decode().lower()
    assert "<html" not in ok.content.decode().lower()

    missing = client.post(f"/verify/{stmt.verify_code}/check", HTTP_HX_REQUEST="true")
    assert missing.status_code == 200
    assert "choose a pdf" in missing.content.decode().lower()
    assert "<html" not in missing.content.decode().lower()

    oversized = SimpleUploadedFile(
        "huge.pdf",
        b"0" * (MAX_UPLOAD_BYTES + 1),
        content_type="application/pdf",
    )
    too_big = client.post(
        f"/verify/{stmt.verify_code}/check",
        {"file": oversized},
        HTTP_HX_REQUEST="true",
    )
    assert too_big.status_code == 200
    assert "5 mb" in too_big.content.decode().lower()
    assert "<html" not in too_big.content.decode().lower()

    not_found = client.post("/verify/DOES_NOT_EXIST/check", HTTP_HX_REQUEST="true")
    assert not_found.status_code == 200
    assert "not found" in not_found.content.decode().lower()
    assert "<html" not in not_found.content.decode().lower()


@pytest.mark.django_db
def test_verify_rate_limit_blocks_after_limit_and_htmx_partial(monkeypatch):
    stmt = _create_statement(monkeypatch)
    client = Client()

    for _ in range(VERIFY_RATE_LIMIT):
        assert client.get(f"/verify/{stmt.verify_code}").status_code == 200

    blocked = client.get(f"/verify/{stmt.verify_code}")
    assert blocked.status_code == 429
    assert blocked["X-Frame-Options"] == "DENY"
    assert "too many requests" in blocked.content.decode().lower()

    htmx_blocked = client.post(f"/verify/{stmt.verify_code}/check", HTTP_HX_REQUEST="true")
    assert htmx_blocked.status_code == 200
    assert "too many requests" in htmx_blocked.content.decode().lower()
    assert "<html" not in htmx_blocked.content.decode().lower()


@pytest.mark.django_db
def test_rate_limit_ignores_spoofed_x_forwarded_for(monkeypatch, settings):
    settings.TRUSTED_PROXY_COUNT = 0
    stmt = _create_statement(monkeypatch)
    client = Client()

    for i in range(VERIFY_RATE_LIMIT):
        resp = client.get(
            f"/verify/{stmt.verify_code}",
            HTTP_X_FORWARDED_FOR=f"10.0.0.{i + 1}",
        )
        assert resp.status_code == 200

    blocked = client.get(
        f"/verify/{stmt.verify_code}",
        HTTP_X_FORWARDED_FOR="10.0.0.250",
    )
    assert blocked.status_code == 429


def test_get_client_ip_with_trusted_proxy_count(settings):
    rf = RequestFactory()
    req = rf.get(
        "/",
        REMOTE_ADDR="127.0.0.1",
        HTTP_X_FORWARDED_FOR="198.51.100.1, 203.0.113.9",
    )

    settings.TRUSTED_PROXY_COUNT = 0
    assert get_client_ip(req) == "127.0.0.1"

    settings.TRUSTED_PROXY_COUNT = 1
    assert get_client_ip(req) == "203.0.113.9"

    settings.TRUSTED_PROXY_COUNT = 2
    assert get_client_ip(req) == "198.51.100.1"

    settings.TRUSTED_PROXY_COUNT = 3
    assert get_client_ip(req) == "127.0.0.1"
