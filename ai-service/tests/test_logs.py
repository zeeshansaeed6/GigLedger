import base64
import time

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.db import Base, ExtractionLog, normalize_db_url
from app.main import app
from app.services import logs
from app.services.rate_limit import rate_limiter


def test_extraction_log_schema_is_metadata_only():
    assert ExtractionLog.__table__.schema == "ai"
    columns = set(ExtractionLog.__table__.columns.keys())
    assert columns == {
        "id",
        "kind",
        "model",
        "prompt_version",
        "latency_ms",
        "status",
        "created_at",
    }


def test_normalize_db_url():
    assert normalize_db_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_db_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_db_url("postgresql+psycopg://u:p@h/db") == "postgresql+psycopg://u:p@h/db"


def test_record_log_noop_when_database_url_empty(monkeypatch):
    monkeypatch.setattr(settings, "database_url", "")
    monkeypatch.setattr(logs, "get_session_factory", lambda: None)
    assert (
        logs.record_extraction_log_sync("screenshot", "stub", "stub", time.monotonic(), "stub")
        is False
    )


def test_record_log_persists_metadata_to_db(monkeypatch):
    engine = create_engine("sqlite:///:memory:").execution_options(
        schema_translate_map={"ai": None}
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(logs, "get_session_factory", lambda: factory)

    ok = logs.record_extraction_log_sync(
        kind="notification",
        model="gemini-test",
        prompt_version="notification_v1",
        started_monotonic=time.monotonic() - 0.05,
        status="ok",
    )
    assert ok is True

    with factory() as session:
        rows = session.query(ExtractionLog).all()
        assert len(rows) == 1
        row = rows[0]
        assert row.kind == "notification"
        assert row.model == "gemini-test"
        assert row.prompt_version == "notification_v1"
        assert row.status == "ok"
        assert row.latency_ms >= 0


def test_record_log_retries_once_on_cold_start(monkeypatch):
    engine = create_engine("sqlite:///:memory:").execution_options(
        schema_translate_map={"ai": None}
    )
    Base.metadata.create_all(engine)
    real_factory = sessionmaker(bind=engine, expire_on_commit=False)
    attempts = {"count": 0}

    class FlakySession:
        def __enter__(self):
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise OperationalError("SELECT 1", {}, Exception("cold start"))
            self._inner = real_factory()
            return self._inner

        def __exit__(self, exc_type, exc, tb):
            if hasattr(self, "_inner"):
                self._inner.close()

    monkeypatch.setattr(logs, "get_session_factory", lambda: FlakySession)
    ok = logs.record_extraction_log_sync("screenshot", "gemini-test", "v1", time.monotonic(), "ok")
    assert ok is True
    assert attempts["count"] == 2


def test_record_log_does_not_raise_if_db_down(monkeypatch):
    class DownSession:
        def __enter__(self):
            raise OperationalError("SELECT 1", {}, Exception("db down"))

        def __exit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr(logs, "get_session_factory", lambda: DownSession)
    ok = logs.record_extraction_log_sync("appeal", "gemini-test", "v1", time.monotonic(), "error")
    assert ok is False


def test_raising_logger_does_not_fail_request(monkeypatch):
    rate_limiter.reset()

    def _boom(*_args, **_kwargs):
        raise RuntimeError("db boom")

    monkeypatch.setattr(logs, "record_extraction_log_sync", _boom)
    client = TestClient(app)
    headers = {"X-Internal-Key": "change-me"}
    tiny_png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )

    r1 = client.post(
        "/v1/extract/screenshot",
        headers=headers,
        files={"image": ("earn.png", tiny_png, "image/png")},
    )
    assert r1.status_code == 200

    r2 = client.post(
        "/v1/extract/notification",
        headers=headers,
        json={"package": "in.swiggy.deliveryapp", "postedAt": "2026-12-22T21:00:00Z"},
    )
    assert r2.status_code == 200

    r3 = client.post(
        "/v1/appeal/draft",
        headers=headers,
        json={"platform": "swiggy"},
    )
    assert r3.status_code == 200
    rate_limiter.reset()
