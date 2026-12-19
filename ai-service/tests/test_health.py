from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_extract_requires_key():
    assert client.post("/v1/extract/screenshot").status_code == 401
    ok = client.post("/v1/extract/screenshot", headers={"X-Internal-Key": "change-me"})
    assert ok.status_code == 200
