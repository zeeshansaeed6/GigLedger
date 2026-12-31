import uuid
from datetime import UTC, date, datetime, timedelta

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.db import connection
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext

from statements.digest import pdf_digest
from statements.models import Statement
from webview.auth import csrf_failure


@pytest.fixture(scope="module")
def rsa_keypair() -> tuple[str, str]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    pub_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return priv_pem, pub_pem


@pytest.fixture()
def other_private_key() -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()


def _sign_token(
    private_key: str,
    user_id: str | uuid.UUID,
    *,
    audience: str = "portal",
    expires_delta: timedelta = timedelta(minutes=2),
    include_sub: bool = True,
) -> str:
    now = datetime.now(UTC)
    claims: dict[str, object] = {
        "aud": audience,
        "iat": now,
        "exp": now + expires_delta,
    }
    if include_sub:
        claims["sub"] = str(user_id)
    return jwt.encode(claims, private_key, algorithm="RS256")


def _make_statement(
    user_id: uuid.UUID,
    verify_code: str,
    pdf_bytes: bytes = b"%PDF-1.4",
) -> Statement:
    return Statement.objects.create(
        user_id=user_id,
        date_from=date(2026, 12, 1),
        date_to=date(2026, 12, 31),
        snapshot={"entriesCount": 1},
        pdf=pdf_bytes,
        pdf_sha256=pdf_digest(pdf_bytes),
        verify_code=verify_code,
    )


@pytest.mark.django_db
def test_enter_exchanges_valid_token_and_sets_secure_session_cookie(rsa_keypair, settings):
    priv, pub = rsa_keypair
    settings.JWT_PUBLIC_KEY = pub
    user_id = uuid.uuid4()
    token = _sign_token(priv, user_id)
    client = Client()

    resp = client.get(f"/m/enter?t={token}&next=/m/insights")
    assert resp.status_code == 302
    assert resp["Location"] == "/m/insights"
    assert resp["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in resp["Content-Security-Policy"]
    assert resp["Referrer-Policy"] == "same-origin"
    assert resp["Cache-Control"] == "no-store"

    session_cookie = resp.cookies[settings.SESSION_COOKIE_NAME]
    assert session_cookie["httponly"]
    assert session_cookie["samesite"] == "Lax"

    page = client.get("/m/insights")
    assert page.status_code == 200
    assert "pooled peer insights" in page.content.decode().lower()


@pytest.mark.django_db
def test_direct_token_url_strips_jwt_from_location(rsa_keypair, settings):
    priv, pub = rsa_keypair
    settings.JWT_PUBLIC_KEY = pub
    user_id = uuid.uuid4()
    stmt = _make_statement(user_id, "DIRECT123456")
    token = _sign_token(priv, user_id)
    client = Client()

    resp = client.get(f"/m/statements?t={token}")
    assert resp.status_code == 302
    assert resp["Location"] == "/m/statements"
    assert "?t=" not in resp["Location"]

    page = client.get("/m/statements")
    assert page.status_code == 200
    assert stmt.verify_code in page.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "bad_next",
    ["https://evil.example", "//evil.example", "/admin/", "/verify/ABC"],
)
def test_enter_blocks_open_redirects(rsa_keypair, settings, bad_next):
    priv, pub = rsa_keypair
    settings.JWT_PUBLIC_KEY = pub
    token = _sign_token(priv, uuid.uuid4())
    resp = Client().get(f"/m/enter?t={token}&next={bad_next}")
    assert resp.status_code == 302
    assert resp["Location"] == "/m/statements"


@pytest.mark.django_db
def test_invalid_tokens_and_unauthenticated_requests_return_403(
    rsa_keypair,
    other_private_key,
    settings,
):
    priv, pub = rsa_keypair
    settings.JWT_PUBLIC_KEY = pub
    user_id = uuid.uuid4()
    client = Client()

    # No session
    assert client.get("/m/statements").status_code == 403
    assert client.get("/m/insights").status_code == 403
    assert client.get("/m/enter").status_code == 403

    # Expired token
    expired = _sign_token(priv, user_id, expires_delta=timedelta(seconds=-5))
    assert client.get(f"/m/enter?t={expired}").status_code == 403

    # API audience token must NOT work on portal WebView
    wrong_aud = _sign_token(priv, user_id, audience="api")
    assert client.get(f"/m/enter?t={wrong_aud}").status_code == 403

    # Signed with a different private key
    wrong_key = _sign_token(other_private_key, user_id)
    assert client.get(f"/m/enter?t={wrong_key}").status_code == 403

    # Missing or non-UUID subject
    no_sub = _sign_token(priv, user_id, include_sub=False)
    assert client.get(f"/m/enter?t={no_sub}").status_code == 403
    bad_sub = _sign_token(priv, "not-a-uuid")
    assert client.get(f"/m/enter?t={bad_sub}").status_code == 403

    # Direct URL with invalid token
    assert client.get(f"/m/statements?t={wrong_aud}").status_code == 403

    # Missing public key fails closed
    settings.JWT_PUBLIC_KEY = ""
    valid = _sign_token(priv, user_id)
    assert client.get(f"/m/enter?t={valid}").status_code == 403


@pytest.mark.django_db
def test_session_isolation_ignores_url_user_id_and_blocks_cross_user_actions(
    rsa_keypair,
    settings,
):
    priv, pub = rsa_keypair
    settings.JWT_PUBLIC_KEY = pub
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    stmt_a = _make_statement(user_a, "USERA1234567", b"%PDF-1.4 user-a")
    stmt_b = _make_statement(user_b, "USERB1234567", b"%PDF-1.4 user-b")

    client = Client()
    client.get(f"/m/enter?t={_sign_token(priv, user_b)}")

    with CaptureQueriesContext(connection) as queries:
        page = client.get(f"/m/statements?userId={user_a}")

    assert page.status_code == 200
    html = page.content.decode()
    assert stmt_b.verify_code in html
    assert stmt_a.verify_code not in html
    assert "verified income" not in html.lower()

    select_sql = " ".join(q["sql"] for q in queries)
    assert '"pdf"' not in select_sql
    assert '"snapshot"' not in select_sql

    # Cross-user PDF download and revoke return 404
    assert client.get(f"/m/statements/{stmt_a.id}/pdf").status_code == 404
    assert client.post(f"/m/statements/{stmt_a.id}/revoke").status_code == 404

    # Own PDF download works
    pdf_resp = client.get(f"/m/statements/{stmt_b.id}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp["Content-Type"] == "application/pdf"
    assert pdf_resp["X-Content-Type-Options"] == "nosniff"
    assert pdf_resp.content == b"%PDF-1.4 user-b"


@pytest.mark.django_db
def test_webview_revoke_confirmation_htmx_and_empty_state(rsa_keypair, settings):
    priv, pub = rsa_keypair
    settings.JWT_PUBLIC_KEY = pub
    user_id = uuid.uuid4()
    client = Client()
    client.get(f"/m/enter?t={_sign_token(priv, user_id)}")

    empty = client.get("/m/statements")
    assert empty.status_code == 200
    assert "no statements yet" in empty.content.decode().lower()

    stmt = _make_statement(user_id, "REVOKEWV1234")
    list_html = client.get("/m/statements").content.decode()
    assert f'href="/m/statements/{stmt.id}/revoke"' in list_html
    assert "<form" not in list_html

    # GET confirmation page does NOT mutate state
    confirm = client.get(f"/m/statements/{stmt.id}/revoke")
    assert confirm.status_code == 200
    confirm_html = confirm.content.decode()
    assert "withdraw this statement?" in confirm_html.lower()
    assert "yes, withdraw statement" in confirm_html.lower()
    stmt.refresh_from_db()
    assert stmt.is_revoked is False

    # Non-JS POST withdraws and redirects back to /m/statements
    done = client.post(f"/m/statements/{stmt.id}/revoke")
    assert done.status_code == 302
    assert done["Location"] == "/m/statements"
    stmt.refresh_from_db()
    assert stmt.is_revoked is True

    # HTMX POST returns updated card partial
    htmx = client.post(f"/m/statements/{stmt.id}/revoke", HTTP_HX_REQUEST="true")
    assert htmx.status_code == 200
    html = htmx.content.decode()
    assert "withdrawn" in html.lower()
    assert "<html" not in html.lower()


@pytest.mark.django_db
def test_webview_expired_session_and_csrf_failure_show_friendly_message(rsa_keypair, settings):
    priv, pub = rsa_keypair
    settings.JWT_PUBLIC_KEY = pub
    owner = uuid.uuid4()
    other = uuid.uuid4()
    stmt = _make_statement(owner, "EXPIRED12345")

    # Cross-user GET confirmation page is blocked with 404
    other_client = Client()
    other_client.get(f"/m/enter?t={_sign_token(priv, other)}")
    assert other_client.get(f"/m/statements/{stmt.id}/revoke").status_code == 404

    # Expired/missing session (non-HTMX returns 403, HTMX returns swappable 200 partial)
    anon = Client()
    resp = anon.post(f"/m/statements/{stmt.id}/revoke")
    assert resp.status_code == 403
    assert "Link expired. Open it again from the app." in resp.content.decode()

    htmx_resp = anon.post(f"/m/statements/{stmt.id}/revoke", HTTP_HX_REQUEST="true")
    assert htmx_resp.status_code == 200
    assert "Link expired. Open it again from the app." in htmx_resp.content.decode()
    assert "<html" not in htmx_resp.content.decode().lower()

    # CSRF failure on /m/* shows the same friendly message
    rf = RequestFactory()
    csrf_req = rf.post(f"/m/statements/{stmt.id}/revoke")
    csrf_resp = csrf_failure(csrf_req, reason="CSRF cookie not set.")
    assert csrf_resp.status_code == 403
    assert "Link expired. Open it again from the app." in csrf_resp.content.decode()

    csrf_htmx_req = rf.post(f"/m/statements/{stmt.id}/revoke", HTTP_HX_REQUEST="true")
    csrf_htmx_resp = csrf_failure(csrf_htmx_req, reason="CSRF cookie not set.")
    assert csrf_htmx_resp.status_code == 200
    assert "Link expired. Open it again from the app." in csrf_htmx_resp.content.decode()
    assert "<html" not in csrf_htmx_resp.content.decode().lower()
