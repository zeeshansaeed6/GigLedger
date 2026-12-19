from datetime import date
from decimal import Decimal

import pytest

from core.errors import ApiError
from statements.calc import EarningRow, ExpenseRow, calculate_statement, validate_statement_range


def test_calculate_statement_full_breakdown():
    earnings = [
        EarningRow(
            platform="swiggy",
            date_from=date(2026, 12, 1),
            date_to=date(2026, 12, 15),
            amount_inr=Decimal("25100.00"),
            trips=380,
            online_hours=Decimal("100.00"),
        ),
        EarningRow(
            platform="rapido",
            date_from=date(2026, 12, 16),
            date_to=date(2026, 12, 31),
            amount_inr=Decimal("16150.50"),
            trips=232,
            online_hours=Decimal("78.50"),
        ),
    ]
    expenses = [
        ExpenseRow(category="fuel", amount_inr=Decimal("6800.00"), spent_on=date(2026, 12, 10)),
        ExpenseRow(category="data", amount_inr=Decimal("3000.00"), spent_on=date(2026, 12, 20)),
    ]

    result = calculate_statement(earnings, expenses, date(2026, 12, 1), date(2026, 12, 31))

    assert result["range"] == {"from": "2026-12-01", "to": "2026-12-31"}
    assert result["totals"] == {
        "earningsInr": 41250.5,
        "expensesInr": 9800.0,
        "netInr": 31450.5,
        "trips": 612,
        "onlineHours": 178.5,
        "trueHourlyInr": 176.19,
        "coveragePct": 100,
    }
    assert result["byPlatform"] == [
        {"platform": "swiggy", "earningsInr": 25100.0},
        {"platform": "rapido", "earningsInr": 16150.5},
    ]
    assert result["byMonth"] == [{"month": "2026-12", "earningsInr": 41250.5}]
    assert result["entriesCount"] == 2


def test_calculate_statement_partial_hours_and_coverage():
    earnings = [
        EarningRow(
            "swiggy",
            date(2026, 12, 1),
            date(2026, 12, 1),
            Decimal("1000.00"),
            10,
            Decimal(5),
        ),
        EarningRow("swiggy", date(2026, 12, 2), date(2026, 12, 2), Decimal("500.00"), 5, None),
        EarningRow(
            "zomato",
            date(2026, 12, 3),
            date(2026, 12, 3),
            Decimal("700.00"),
            7,
            Decimal(5),
        ),
    ]
    expenses = [ExpenseRow("fuel", Decimal("200.00"), date(2026, 12, 2))]

    result = calculate_statement(earnings, expenses, date(2026, 12, 1), date(2026, 12, 31))

    assert result["totals"]["netInr"] == 2000.0
    assert result["totals"]["onlineHours"] == 10.0
    assert result["totals"]["trueHourlyInr"] == 200.0
    assert result["totals"]["coveragePct"] == 67


def test_calculate_statement_coverage_rounds_half_up_1_of_8():
    # 1 / 8 = 12.5%; half-up matches JS Math.round (13%, not Python banker's rounding 12%).
    earnings = [
        EarningRow(
            "swiggy",
            date(2026, 12, day),
            date(2026, 12, day),
            Decimal("100.00"),
            1,
            Decimal(2) if day == 1 else None,
        )
        for day in range(1, 9)
    ]
    result = calculate_statement(earnings, [], date(2026, 12, 1), date(2026, 12, 31))
    assert result["totals"]["coveragePct"] == 13


def test_calculate_statement_includes_week_crossing_end_date():
    earnings = [
        EarningRow(
            "swiggy",
            date(2026, 12, 28),
            date(2027, 1, 3),
            Decimal("1200.00"),
            12,
            Decimal(6),
        ),
        EarningRow(
            "swiggy",
            date(2027, 1, 1),
            date(2027, 1, 7),
            Decimal("999.00"),
            9,
            Decimal(5),
        ),
    ]
    result = calculate_statement(earnings, [], date(2026, 12, 1), date(2026, 12, 31))
    assert result["entriesCount"] == 1
    assert result["totals"]["earningsInr"] == 1200.0
    assert result["byMonth"] == [{"month": "2026-12", "earningsInr": 1200.0}]


def test_calculate_statement_without_hours_returns_null_hourly_rate():
    earnings = [
        EarningRow("uber", date(2026, 12, 5), date(2026, 12, 5), Decimal("800.00"), 6, None),
    ]
    result = calculate_statement(earnings, [], date(2026, 12, 1), date(2026, 12, 31))
    assert result["totals"]["onlineHours"] == 0.0
    assert result["totals"]["trueHourlyInr"] is None
    assert result["totals"]["coveragePct"] == 0


def test_calculate_statement_decimal_precision_and_month_sorting():
    earnings = [
        EarningRow(
            "swiggy", date(2026, 12, 1), date(2026, 12, 1), Decimal("0.10"), 1, Decimal(1)
        ),
        EarningRow(
            "swiggy", date(2026, 10, 1), date(2026, 10, 1), Decimal("0.20"), 1, Decimal(1)
        ),
    ]
    result = calculate_statement(earnings, [], date(2026, 10, 1), date(2026, 12, 31))
    assert result["totals"]["earningsInr"] == 0.3
    assert result["byMonth"] == [
        {"month": "2026-10", "earningsInr": 0.2},
        {"month": "2026-12", "earningsInr": 0.1},
    ]


def test_calculate_statement_filters_inclusive_range_and_handles_negative_net():
    earnings = [
        EarningRow(
            "swiggy", date(2026, 11, 30), date(2026, 11, 30), Decimal("999.00"), 9, Decimal(5)
        ),
        EarningRow(
            "swiggy", date(2026, 12, 1), date(2026, 12, 1), Decimal("300.00"), 3, Decimal(2)
        ),
        EarningRow(
            "swiggy", date(2027, 1, 1), date(2027, 1, 1), Decimal("999.00"), 9, Decimal(5)
        ),
    ]
    expenses = [
        ExpenseRow("fuel", Decimal("500.00"), date(2026, 11, 30)),
        ExpenseRow("emi", Decimal("500.00"), date(2026, 12, 31)),
    ]
    result = calculate_statement(earnings, expenses, date(2026, 12, 1), date(2026, 12, 31))
    assert result["entriesCount"] == 1
    assert result["totals"]["earningsInr"] == 300.0
    assert result["totals"]["expensesInr"] == 500.0
    assert result["totals"]["netInr"] == -200.0
    assert result["totals"]["trueHourlyInr"] == -100.0


def test_calculate_statement_rejects_empty_earnings():
    with pytest.raises(ApiError) as exc:
        calculate_statement([], [], date(2026, 12, 1), date(2026, 12, 31))
    assert exc.value.code == "NO_EARNINGS"
    assert exc.value.status_code == 422


def test_validate_statement_range_rules():
    validate_statement_range(date(2026, 1, 1), date(2027, 1, 1))  # 366 days inclusive max

    with pytest.raises(ApiError) as exc_order:
        validate_statement_range(date(2026, 12, 31), date(2026, 12, 1))
    assert exc_order.value.code == "INVALID_RANGE"
    assert exc_order.value.status_code == 422

    with pytest.raises(ApiError) as exc_long:
        validate_statement_range(date(2026, 1, 1), date(2027, 1, 2))  # 367 days inclusive
    assert exc_long.value.code == "RANGE_TOO_LONG"
    assert exc_long.value.status_code == 422
