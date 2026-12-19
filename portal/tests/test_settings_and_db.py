from types import SimpleNamespace
from urllib.parse import quote

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.db import OperationalError

from config.settings import (
    DEFAULT_INTERNAL_KEY,
    DEFAULT_SECRET_KEY,
    _csv_env,
    _pem_env,
    parse_database_url,
    validate_production_secrets,
)
from core.db import run_with_db_retry


def test_parse_database_url_sqlite_fallback():
    cfg = parse_database_url(None)
    assert cfg["ENGINE"] == "django.db.backends.sqlite3"


def test_parse_database_url_postgres_options():
    scheme = "postgresql"
    user = "portal_svc"
    raw_value = "demo@value"
    encoded_value = quote(raw_value, safe="")
    host = "ep-test.example.invalid"
    url = f"{scheme}://{user}:{encoded_value}@{host}:5433/neondb?sslmode=verify-full"
    cfg = parse_database_url(url, connect_timeout=12)
    assert cfg["ENGINE"] == "django.db.backends.postgresql"
    assert cfg["NAME"] == "neondb"
    assert cfg["USER"] == user
    assert cfg["PASSWORD"] == raw_value
    assert cfg["HOST"] == host
    assert cfg["PORT"] == 5433
    assert cfg["CONN_HEALTH_CHECKS"] is True
    assert cfg["OPTIONS"] == {"sslmode": "verify-full", "connect_timeout": 12}


def test_validate_production_secrets_fails_closed():
    with pytest.raises(ImproperlyConfigured, match="DJANGO_SECRET_KEY"):
        validate_production_secrets(
            debug=False, secret_key=DEFAULT_SECRET_KEY, internal_key="strong-internal"
        )
    with pytest.raises(ImproperlyConfigured, match="DJANGO_SECRET_KEY"):
        validate_production_secrets(debug=False, secret_key="   ", internal_key="strong-internal")
    with pytest.raises(ImproperlyConfigured, match="PORTAL_INTERNAL_KEY"):
        validate_production_secrets(
            debug=False, secret_key="strong-secret", internal_key=DEFAULT_INTERNAL_KEY
        )
    with pytest.raises(ImproperlyConfigured, match="PORTAL_INTERNAL_KEY"):
        validate_production_secrets(debug=False, secret_key="strong-secret", internal_key="")


def test_validate_production_secrets_allows_dev_or_strong_values():
    validate_production_secrets(
        debug=True, secret_key=DEFAULT_SECRET_KEY, internal_key=DEFAULT_INTERNAL_KEY
    )
    validate_production_secrets(
        debug=False, secret_key="strong-secret", internal_key="strong-internal"
    )


def test_csv_env_strips_and_drops_empty(monkeypatch):
    monkeypatch.setenv("TEST_CSV_ENV", " localhost, , 127.0.0.1 ,")
    assert _csv_env("TEST_CSV_ENV") == ["localhost", "127.0.0.1"]


def test_pem_env_unescapes_newlines(monkeypatch):
    monkeypatch.setenv("TEST_PEM_ENV", "line1\\nline2\\n")
    assert _pem_env("TEST_PEM_ENV") == "line1\nline2"


def test_run_with_db_retry_recovers_once(monkeypatch):
    closed = {"count": 0}

    def fake_close():
        closed["count"] += 1

    monkeypatch.setattr("core.db.close_old_connections", lambda: None)
    monkeypatch.setattr("core.db.connection", SimpleNamespace(close=fake_close))
    attempts = {"count": 0}

    def flaky():
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise OperationalError("cold start")
        return "ok"

    assert run_with_db_retry(flaky, retries=1, delay_seconds=0) == "ok"
    assert attempts["count"] == 2
    assert closed["count"] == 1


def test_run_with_db_retry_raises_after_limit(monkeypatch):
    monkeypatch.setattr("core.db.close_old_connections", lambda: None)
    monkeypatch.setattr("core.db.connection", SimpleNamespace(close=lambda: None))

    def always_fails():
        raise OperationalError("db down")

    with pytest.raises(OperationalError, match="db down"):
        run_with_db_retry(always_fails, retries=1, delay_seconds=0)


def test_run_with_db_retry_does_not_retry_non_db_error():
    attempts = {"count": 0}

    def bad_input():
        attempts["count"] += 1
        raise ValueError("not transient")

    with pytest.raises(ValueError, match="not transient"):
        run_with_db_retry(bad_input, retries=2, delay_seconds=0)
    assert attempts["count"] == 1
