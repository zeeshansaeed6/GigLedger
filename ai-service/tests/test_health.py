import base64

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.cache import extraction_cache
from app.services.rate_limit import rate_limiter

client = TestClient(app)

VALID_HEADERS = {"X-Internal-Key": "change-me"}
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


@pytest.fixture(autouse=True)
def reset_limiter():
    rate_limiter.reset()
    extraction_cache.clear()
    yield
    rate_limiter.reset()
    extraction_cache.clear()


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "model" in body


def test_extract_requires_key():
    res = client.post(
        "/v1/extract/screenshot",
        files={"image": ("earn.png", TINY_PNG, "image/png")},
    )
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"

    ok = client.post(
        "/v1/extract/screenshot",
        headers=VALID_HEADERS,
        files={"image": ("earn.png", TINY_PNG, "image/png")},
    )
    assert ok.status_code == 200
