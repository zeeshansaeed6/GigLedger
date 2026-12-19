import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.rate_limit import rate_limiter

client = TestClient(app)

VALID_HEADERS = {"X-Internal-Key": "change-me"}
TINY_PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"


@pytest.fixture(autouse=True)
def reset_limiter():
    rate_limiter.reset()
    yield
    rate_limiter.reset()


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
