import base64

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import settings
from app.main import app
from app.schemas import ExtractedEarning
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


def test_screenshot_rejects_unsupported_media_type():
    res = client.post(
        "/v1/extract/screenshot",
        headers=VALID_HEADERS,
        files={"image": ("notes.txt", b"hello", "text/plain")},
    )
    assert res.status_code == 415
    assert res.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_screenshot_rejects_empty_image():
    res = client.post(
        "/v1/extract/screenshot",
        headers=VALID_HEADERS,
        files={"image": ("empty.png", b"", "image/png")},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "EMPTY_IMAGE"


def test_screenshot_rejects_oversized_image(monkeypatch):
    monkeypatch.setattr(settings, "max_image_mb", 1)
    oversized = b"x" * (1024 * 1024 + 1)
    res = client.post(
        "/v1/extract/screenshot",
        headers=VALID_HEADERS,
        files={"image": ("big.jpg", oversized, "image/jpeg")},
    )
    assert res.status_code == 413
    assert res.json()["error"]["code"] == "IMAGE_TOO_LARGE"


def test_notification_rule_contract():
    res = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={
            "package": "in.swiggy.deliveryapp",
            "title": "Payout",
            "text": "Rs 412 credited for 9 trips today",
            "postedAt": "2026-12-22T21:00:00Z",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["platform"] == "swiggy"
    assert data["amountInr"] == 412.0
    assert data["trips"] == 9


def test_appeal_draft_stub_contract():
    res = client.post(
        "/v1/appeal/draft",
        headers=VALID_HEADERS,
        json={
            "platform": "swiggy",
            "occurredOn": "2027-01-18",
            "reasonStated": "Account deactivated for low acceptance rate",
            "workerSummary": {"monthsActive": 14, "totalTrips": 6120, "avgWeeklyEarningsInr": 6900},
            "workerStatement": "I was ill for four days and told support by chat.",
            "language": "en",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert "not legal advice" in data["disclaimer"].lower()
    assert "[Partner ID]" in data["placeholders"]


def test_extracted_earning_bounds():
    with pytest.raises(ValidationError):
        ExtractedEarning(amountInr=-1)
    with pytest.raises(ValidationError):
        ExtractedEarning(amountInr=500001)
    with pytest.raises(ValidationError):
        ExtractedEarning(trips=5001)
    with pytest.raises(ValidationError):
        ExtractedEarning(onlineHours=745)


def test_rate_limit_per_minute(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_per_min", 2)
    for _ in range(2):
        ok = client.post(
            "/v1/extract/notification",
            headers=VALID_HEADERS,
            json={"package": "in.swiggy.deliveryapp", "postedAt": "2026-12-22T21:00:00Z"},
        )
        assert ok.status_code == 200

    blocked = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={"package": "in.swiggy.deliveryapp", "postedAt": "2026-12-22T21:00:00Z"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"


def test_daily_call_cap(monkeypatch):
    monkeypatch.setattr(settings, "daily_call_cap", 1)
    ok = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={"package": "in.swiggy.deliveryapp", "postedAt": "2026-12-22T21:00:00Z"},
    )
    assert ok.status_code == 200

    blocked = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={"package": "in.swiggy.deliveryapp", "postedAt": "2026-12-22T21:00:00Z"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "DAILY_QUOTA_EXCEEDED"


def test_validation_error_omits_input_and_ctx():
    too_long_text = "secret-worker-text-" * 150
    res = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={
            "package": "in.swiggy.deliveryapp",
            "text": too_long_text,
            "postedAt": "2026-12-22T21:00:00Z",
        },
    )
    assert res.status_code == 422
    body = res.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    errors = body["error"]["details"]["errors"]
    assert len(errors) >= 1
    for err in errors:
        assert set(err.keys()) == {"loc", "msg", "type"}
    assert "secret-worker-text" not in res.text
    assert '"input"' not in res.text
    assert '"ctx"' not in res.text
