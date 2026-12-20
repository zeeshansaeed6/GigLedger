import io
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import settings
from app.main import app
from app.services import extractor, ocr_fallback
from app.services.cache import extraction_cache
from app.services.gemini_client import GeminiUnavailableError
from app.services.image_utils import clean_image
from app.services.rate_limit import rate_limiter
from app.services.validators import (
    normalise_and_validate,
    parse_date_value,
    parse_duration_hours,
    parse_inr,
)

client = TestClient(app)
VALID_HEADERS = {"X-Internal-Key": "change-me"}


def _make_image_bytes(size: tuple[int, int] = (100, 100), fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=(20, 120, 80)).save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture(autouse=True)
def reset_state():
    rate_limiter.reset()
    extraction_cache.clear()
    yield
    rate_limiter.reset()
    extraction_cache.clear()


def test_spoofed_magic_bytes_rejected():
    res = client.post(
        "/v1/extract/screenshot",
        headers=VALID_HEADERS,
        files={"image": ("fake.png", b"not-actually-a-png", "image/png")},
    )
    assert res.status_code == 415
    assert res.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_clean_image_resizes_and_strips_exif():
    img = Image.new("RGBA", (2400, 1200), color=(255, 0, 0, 255))
    exif = Image.Exif()
    exif[0x010F] = "TestPhone"
    buf = io.BytesIO()
    img.save(buf, format="PNG", exif=exif)

    cleaned, mime = clean_image(buf.getvalue(), max_side=1600)
    assert mime == "image/jpeg"
    with Image.open(io.BytesIO(cleaned)) as out:
        assert out.mode == "RGB"
        assert max(out.size) == 1600
        assert len(out.getexif()) == 0


def test_normalisation_helpers():
    assert parse_inr("Rs 1,234.50") == 1234.5
    assert parse_inr("₹ 500") == 500.0
    assert parse_date_value("22/12/2026") == date(2026, 12, 22)
    assert parse_date_value("2026-12-22") == date(2026, 12, 22)
    assert parse_duration_hours("6h 20m") == 6.33
    assert parse_duration_hours("45m") == 0.75


def test_validators_flag_out_of_range_and_bad_dates():
    ref = date(2026, 12, 20)
    result = normalise_and_validate(
        {
            "platform": "Swiggy Delivery",
            "periodType": "daily",
            "dateFrom": (ref + timedelta(days=2)).isoformat(),
            "dateTo": (ref - timedelta(days=200)).isoformat(),
            "amountInr": "Rs 6,00,000",
            "onlineHours": "26h 0m",
            "confidence": {"amountInr": 0.99, "dateFrom": 0.95, "onlineHours": 0.9},
        },
        model="gemini-test",
        prompt_version="screenshot_v1",
        today=ref,
    )
    assert result.platform == "swiggy"
    assert result.amountInr is None
    assert result.dateFrom is None
    assert result.dateTo is None
    assert result.onlineHours is None
    assert "amountInr" in result.needsReview
    assert "dateFrom" in result.needsReview
    assert "onlineHours" in result.needsReview
    assert result.confidence["amountInr"] <= 0.2


def test_screenshot_route_gemini_and_sha256_cache(monkeypatch):
    calls = {"count": 0}
    monkeypatch.setattr(settings, "gemini_model", "gemini-2.5-flash")

    async def fake_generate_json(**_kwargs):
        calls["count"] += 1
        return {
            "platform": "zomato",
            "periodType": "daily",
            "dateFrom": "2026-12-19",
            "dateTo": "2026-12-19",
            "amountInr": "₹ 1,180.50",
            "trips": 21,
            "onlineHours": "6h 30m",
            "incentivesInr": "150",
            "confidence": {"platform": 0.95, "dateFrom": 0.92, "amountInr": 0.98},
        }

    monkeypatch.setattr(extractor, "generate_json", fake_generate_json)
    png_bytes = _make_image_bytes()

    r1 = client.post(
        "/v1/extract/screenshot",
        headers=VALID_HEADERS,
        files={"image": ("earn.png", png_bytes, "image/png")},
    )
    assert r1.status_code == 200
    data1 = r1.json()
    assert data1["platform"] == "zomato"
    assert data1["amountInr"] == 1180.5
    assert data1["onlineHours"] == 6.5
    assert data1["model"] == "gemini-2.5-flash"
    assert data1["promptVersion"] == "screenshot_v1"

    r2 = client.post(
        "/v1/extract/screenshot",
        headers=VALID_HEADERS,
        files={"image": ("earn.png", png_bytes, "image/png")},
    )
    assert r2.status_code == 200
    assert calls["count"] == 1


def test_screenshot_fallback_manual_and_tesseract(monkeypatch):
    async def fail_gemini(**_kwargs):
        raise GeminiUnavailableError("down")

    monkeypatch.setattr(extractor, "generate_json", fail_gemini)
    monkeypatch.setattr(settings, "tesseract_enabled", False)

    png_bytes = _make_image_bytes()
    r1 = client.post(
        "/v1/extract/screenshot",
        headers=VALID_HEADERS,
        files={"image": ("earn.png", png_bytes, "image/png")},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["model"] == "fallback-manual"
    assert d1["amountInr"] is None
    assert "amountInr" in d1["needsReview"]

    extraction_cache.clear()
    monkeypatch.setattr(settings, "tesseract_enabled", True)
    monkeypatch.setattr(
        ocr_fallback.pytesseract,
        "image_to_string",
        lambda _img: "Swiggy Today 2026-12-19 Rs 850.00 14 trips 5h 30m",
    )
    r2 = client.post(
        "/v1/extract/screenshot",
        headers=VALID_HEADERS,
        files={"image": ("earn.png", png_bytes, "image/png")},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["model"] == "tesseract-fallback"
    assert d2["platform"] == "swiggy"
    assert d2["amountInr"] == 850.0
    assert d2["trips"] == 14
    assert d2["onlineHours"] == 5.5
