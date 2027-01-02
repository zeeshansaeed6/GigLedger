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
            "Today incentive ₹150 + total earnings Rs 950",
            "swiggy",
            950.0,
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
            "₹2,100.75 earned for 19 rides on 21/12/2026",
            "uber",
            2100.75,
            19,
        ),
        (
            "com.ubercab.driver",
            "Summary",
            "Today online 8h 30m: Rs 1,680 earned for 16 trips",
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
            "Today 7h 15m online, Rs 810 credited for 21 trips",
            "rapido",
            810.0,
            21,
        ),
        ("com.rapido.rider", "Monthly", "Monthly payout summary ₹18,500", "rapido", 18500.0, None),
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


def test_word_boundary_prevents_rs_inside_orders_or_hours():
    from app.schemas import NotificationIn

    r1 = notification_parser.parse_with_rules(
        NotificationIn(
            package="in.swiggy.deliveryapp",
            text="orders 12 earned Rs.500 today",
            postedAt="2026-12-22T15:00:00Z",
        )
    )
    assert r1 is not None
    assert r1.amountInr == 500.0

    r2 = notification_parser.parse_with_rules(
        NotificationIn(
            package="in.swiggy.deliveryapp",
            text="Hours 5h, earned ₹ 999999 today",
            postedAt="2026-12-22T15:00:00Z",
        )
    )
    assert r2 is not None
    # 999999 exceeds 500000 max so validator nulls it & flags needsReview, never 5
    assert r2.amountInr is None
    assert "amountInr" in r2.needsReview
    assert r2.onlineHours == 5.0


def test_total_beats_incentive_and_hours_minutes_parsed():
    from app.schemas import NotificationIn

    res = notification_parser.parse_with_rules(
        NotificationIn(
            package="in.swiggy.deliveryapp",
            text="Incentive ₹150 added. Total earnings today ₹900, 6 hrs 30 mins",
            postedAt="2026-12-22T15:00:00Z",
        )
    )
    assert res is not None
    assert res.amountInr == 900.0
    assert res.incentivesInr == 150.0
    assert res.onlineHours == 6.5


@pytest.mark.parametrize(
    "text",
    [
        "Complete 5 more orders today and earn ₹200 bonus",
        "Get ₹100 incentive on your next 3 trips",
        "Penalty of ₹50 deducted",
        "Cash collected Rs 1,200. Deposit now",
    ],
)
def test_offers_deductions_and_cash_collection_bypass_rules(text):
    from app.schemas import NotificationIn

    assert (
        notification_parser.parse_with_rules(
            NotificationIn(
                package="in.swiggy.deliveryapp",
                text=text,
                postedAt="2026-12-22T15:00:00Z",
            )
        )
        is None
    )


def test_weekly_date_range_sets_date_from_and_date_to():
    from datetime import date

    from app.schemas import NotificationIn

    res = notification_parser.parse_with_rules(
        NotificationIn(
            package="in.swiggy.deliveryapp",
            text="Weekly payout of ₹4500 for 14/12/2026 - 20/12/2026",
            postedAt="2026-12-21T10:00:00Z",
        )
    )
    assert res is not None
    assert res.periodType == "weekly"
    assert res.amountInr == 4500.0
    assert res.dateFrom == date(2026, 12, 14)
    assert res.dateTo == date(2026, 12, 20)


@pytest.mark.parametrize(
    "text",
    [
        "Get ₹200 extra for 5 orders today",
        "₹300 bonus if you finish 10 trips today",
        "आज ₹200 कमाने के लिए 5 ऑर्डर पूरे करें",
        "Total earnings today: 900. Incentive ₹150",
        "Refund of ₹80 to customer",
    ],
)
def test_ambiguous_offers_refunds_and_unreadable_total_go_to_llm(text):
    from app.schemas import NotificationIn

    assert (
        notification_parser.parse_with_rules(
            NotificationIn(
                package="in.swiggy.deliveryapp",
                text=text,
                postedAt="2026-12-22T15:00:00Z",
            )
        )
        is None
    )


def test_total_incentive_does_not_beat_earnings():
    from app.schemas import NotificationIn

    res = notification_parser.parse_with_rules(
        NotificationIn(
            package="in.swiggy.deliveryapp",
            text="Total incentive ₹150. Earnings ₹900 today",
            postedAt="2026-12-22T15:00:00Z",
        )
    )
    assert res is not None
    assert res.amountInr == 900.0
    assert res.incentivesInr == 150.0


@pytest.mark.parametrize(
    ("title", "text", "expected_amount", "expected_incentive"),
    [
        (None, "Today earnings ₹900 Incentive ₹150", 900.0, 150.0),
        (None, "Today earnings ₹900 Incentive: ₹150", 900.0, 150.0),
        (None, "Today earnings ₹900 Incentive - ₹150", 900.0, 150.0),
        ("Today's earnings ₹900", "Incentive ₹150", 900.0, 150.0),
        (None, "You earned ₹850 Bonus ₹100 included", 850.0, 100.0),
    ],
)
def test_earnings_and_incentive_not_swapped(title, text, expected_amount, expected_incentive):
    from app.schemas import NotificationIn

    res = notification_parser.parse_with_rules(
        NotificationIn(
            package="in.swiggy.deliveryapp",
            title=title,
            text=text,
            postedAt="2026-12-22T15:00:00Z",
        )
    )
    assert res is not None
    assert res.amountInr == expected_amount
    assert res.incentivesInr == expected_incentive


@pytest.mark.parametrize(
    "text",
    [
        "Your payout of ₹500 failed",
        "₹200 will be credited after 5 orders",
        "Earnings up to ₹1500 this week",
        "Minimum earnings guarantee ₹800 today",
    ],
)
def test_failed_future_and_guarantee_messages_go_to_llm(text):
    from app.schemas import NotificationIn

    assert (
        notification_parser.parse_with_rules(
            NotificationIn(
                package="in.swiggy.deliveryapp",
                text=text,
                postedAt="2026-12-22T15:00:00Z",
            )
        )
        is None
    )
