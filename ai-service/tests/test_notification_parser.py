import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services import notification_parser
from app.services.gemini_client import GeminiUnavailableError
from app.services.rate_limit import rate_limiter

client = TestClient(app)
VALID_HEADERS = {"X-Internal-Key": "change-me"}


@pytest.fixture(autouse=True)
def reset_state():
    rate_limiter.reset()
    yield
    rate_limiter.reset()


@pytest.mark.parametrize(
    ("package", "title", "text", "expected_platform", "expected_amount", "expected_trips"),
    [
        # Swiggy (5 examples)
        (
            "in.swiggy.deliveryapp",
            "Payout",
            "Rs 412 credited for 9 trips today",
            "swiggy",
            412.0,
            9,
        ),
        (
            "in.swiggy.deliveryapp",
            "Weekly Payout",
            "Weekly payout of ₹6,830 processed",
            "swiggy",
            6830.0,
            None,
        ),
        (
            "in.swiggy.deliveryapp",
            "Earnings",
            "INR 1,250.50 earned for 18 orders today",
            "swiggy",
            1250.5,
            18,
        ),
        (
            "com.swiggy.deliveryapp",
            "Bonus",
            "Today incentive ₹150 + total Rs 950",
            "swiggy",
            150.0,
            None,
        ),
        (
            "in.swiggy.deliveryapp",
            "Shift Summary",
            "You earned ₹780 in 12 deliveries on 2026-12-20",
            "swiggy",
            780.0,
            12,
        ),
        # Zomato (5 examples)
        (
            "com.application.zomato.delivery",
            "Payout",
            "₹540 credited for 11 orders today",
            "zomato",
            540.0,
            11,
        ),
        (
            "com.application.zomato.delivery",
            "Weekly",
            "Weekly earnings Rs 5,420.00 settled",
            "zomato",
            5420.0,
            None,
        ),
        ("com.zomato.delivery", "Daily", "Today's earning ₹890 for 15 trips", "zomato", 890.0, 15),
        (
            "com.application.zomato.delivery",
            "Hindi",
            "आज की कमाई ₹९५०, १४ ऑर्डर",
            "zomato",
            950.0,
            14,
        ),
        (
            "com.application.zomato.delivery",
            "Telugu",
            "ఈ రోజు సంపాదన ₹౭౨౦, ౧౨ ఆర్డర్లు",
            "zomato",
            720.0,
            12,
        ),
        # Uber (5 examples)
        ("com.ubercab.driver", "Trip", "Rs 1,540 earned for 14 trips today", "uber", 1540.0, 14),
        (
            "com.ubercab.driver",
            "Weekly",
            "Weekly payout of INR 10,200 processed",
            "uber",
            10200.0,
            None,
        ),
        (
            "com.ubercab.driver",
            "Daily",
            "₹2,100.75 for 19 rides on 21/12/2026",
            "uber",
            2100.75,
            19,
        ),
        (
            "com.ubercab.driver",
            "Summary",
            "Today online 8h 30m: Rs 1,680 for 16 trips",
            "uber",
            1680.0,
            16,
        ),
        ("com.ubercab.driver", "Bonus", "Rs 300 surge bonus credited today", "uber", 300.0, None),
        # Ola (5 examples)
        (
            "com.olacabs.oladriver",
            "Payout",
            "Rs 1,320 credited for 12 rides today",
            "ola",
            1320.0,
            12,
        ),
        (
            "com.olacabs.oladriver",
            "Weekly",
            "Weekly payout ₹8,900 transferred",
            "ola",
            8900.0,
            None,
        ),
        (
            "com.olacabs.oladriver",
            "Daily",
            "Today earnings INR 990.50 (10 trips)",
            "ola",
            990.5,
            10,
        ),
        ("com.olacabs.oladriver", "Hindi", "आज की कमाई Rs ४८०, ६ ट्रिप", "ola", 480.0, 6),
        (
            "com.olacabs.oladriver",
            "Summary",
            "₹1,100 earned on 2026-12-22 for 11 rides",
            "ola",
            1100.0,
            11,
        ),
        # Rapido (5 examples)
        ("com.rapido.rider", "Payout", "₹690 credited for 19 rides today", "rapido", 690.0, 19),
        (
            "com.rapido.rider",
            "Weekly",
            "Weekly payout of Rs 4,650 processed",
            "rapido",
            4650.0,
            None,
        ),
        ("com.rapido.rider", "Telugu", "ఈ రోజు సంపాదన ₹౫౪౦, ౧౪ ట్రిప్పులు", "rapido", 540.0, 14),
        (
            "com.rapido.rider",
            "Daily",
            "Today 7h 15m online, Rs 810 for 21 trips",
            "rapido",
            810.0,
            21,
        ),
        ("com.rapido.rider", "Monthly", "Monthly summary ₹18,500", "rapido", 18500.0, None),
        # Zepto & Blinkit (5 examples)
        (
            "com.zepto.rider",
            "Payout",
            "Rs 1,050 credited for 24 deliveries today",
            "zepto",
            1050.0,
            24,
        ),
        ("com.zepto.rider", "Weekly", "Weekly payout ₹7,100 settled", "zepto", 7100.0, None),
        (
            "com.blinkit.partner",
            "Payout",
            "₹1,120 earned for 26 orders today",
            "blinkit",
            1120.0,
            26,
        ),
        (
            "com.grofers.delivery",
            "Daily",
            "Today's payout Rs 940 for 20 deliveries",
            "blinkit",
            940.0,
            20,
        ),
        (
            "com.blinkit.partner",
            "Weekly",
            "Weekly payout of INR 7,800 processed",
            "blinkit",
            7800.0,
            None,
        ),
    ],
)
def test_notification_rules_across_platforms(
    package, title, text, expected_platform, expected_amount, expected_trips
):
    res = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={
            "package": package,
            "title": title,
            "text": text,
            "postedAt": "2026-12-22T15:00:00Z",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["platform"] == expected_platform
    assert data["amountInr"] == expected_amount
    assert data["trips"] == expected_trips
    assert data["model"] == "rules"
    assert data["confidence"]["amountInr"] == 0.95


def test_date_inferred_only_when_today_or_explicit_date():
    # "today" -> infers IST date from postedAt (2026-12-22 20:00 UTC == 2026-12-23 01:30 IST)
    r_today = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={
            "package": "in.swiggy.deliveryapp",
            "text": "Rs 500 credited today",
            "postedAt": "2026-12-22T20:00:00Z",
        },
    )
    assert r_today.status_code == 200
    assert r_today.json()["dateFrom"] == "2026-12-23"
    assert r_today.json()["periodType"] == "daily"

    # No "today" and no explicit date -> dateFrom stays null and flagged in needsReview
    r_no_date = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={
            "package": "in.swiggy.deliveryapp",
            "text": "Weekly payout of Rs 6,830 processed",
            "postedAt": "2026-12-22T15:00:00Z",
        },
    )
    assert r_no_date.status_code == 200
    assert r_no_date.json()["dateFrom"] is None
    assert "dateFrom" in r_no_date.json()["needsReview"]


def test_unknown_package_returns_null_platform_and_low_confidence():
    res = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={
            "package": "com.unknown.chatapp",
            "text": "Rs 500 credited today",
            "postedAt": "2026-12-22T15:00:00Z",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["platform"] is None
    assert data["confidence"]["platform"] <= 0.2
    assert "platform" in data["needsReview"]


def test_llm_fallback_caps_confidence_at_0_8(monkeypatch):
    monkeypatch.setattr(settings, "gemini_model", "gemini-3.5-flash-lite")

    async def fake_generate_json(**_kwargs):
        return {
            "platform": "swiggy",
            "periodType": "daily",
            "dateFrom": "2026-12-22",
            "dateTo": "2026-12-22",
            "amountInr": 640.0,
            "trips": 11,
            "confidence": {"platform": 0.99, "dateFrom": 0.95, "amountInr": 0.98},
        }

    monkeypatch.setattr(notification_parser, "generate_json", fake_generate_json)
    res = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={
            "package": "in.swiggy.deliveryapp",
            "title": "Settlement",
            "text": "Your payout of six hundred forty is complete for today",
            "postedAt": "2026-12-22T15:00:00Z",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["amountInr"] == 640.0
    assert data["model"] == "gemini-3.5-flash-lite"
    assert all(v <= 0.8 for v in data["confidence"].values())


def test_llm_fallback_when_gemini_unavailable(monkeypatch):
    async def fail_gemini(**_kwargs):
        raise GeminiUnavailableError("down")

    monkeypatch.setattr(notification_parser, "generate_json", fail_gemini)
    res = client.post(
        "/v1/extract/notification",
        headers=VALID_HEADERS,
        json={
            "package": "com.ubercab.driver",
            "text": "Your settlement is ready",
            "postedAt": "2026-12-22T15:00:00Z",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["platform"] == "uber"
    assert data["amountInr"] is None
    assert data["model"] == "fallback-manual"
    assert "amountInr" in data["needsReview"]
