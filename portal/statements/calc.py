"""Pure income statement calculation functions (no database access)."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from core.errors import ApiError

MAX_RANGE_DAYS = 366
TWO_PLACES = Decimal("0.01")


@dataclass(frozen=True)
class EarningRow:
    platform: str
    date_from: date
    date_to: date
    amount_inr: Decimal
    trips: int | None = None
    online_hours: Decimal | None = None
    incentives_inr: Decimal | None = None


@dataclass(frozen=True)
class ExpenseRow:
    category: str
    amount_inr: Decimal
    spent_on: date


def _round2(value: Decimal) -> float:
    return float(value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP))


def _to_decimal(value: Decimal | float | str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def validate_statement_range(date_from: date, date_to: date) -> None:
    """Validate that [date_from, date_to] is ordered and at most 366 days inclusive.

    366 days inclusive covers a full leap year (e.g. 2024-01-01 through 2024-12-31).
    """
    if date_to < date_from:
        raise ApiError(
            "INVALID_RANGE",
            "End date must not be before start date.",
            status_code=422,
            details={"from": date_from.isoformat(), "to": date_to.isoformat()},
        )
    inclusive_days = (date_to - date_from).days + 1
    if inclusive_days > MAX_RANGE_DAYS:
        raise ApiError(
            "RANGE_TOO_LONG",
            "Statement range cannot exceed 366 days inclusive.",
            status_code=422,
            details={"from": date_from.isoformat(), "to": date_to.isoformat()},
        )


def calculate_statement(
    earnings: Sequence[EarningRow],
    expenses: Sequence[ExpenseRow],
    date_from: date,
    date_to: date,
) -> dict[str, Any]:
    """Calculate statement totals and breakdowns from confirmed earnings and expenses."""
    validate_statement_range(date_from, date_to)

    # Match core-api /summary: include any earning whose date_from falls within [from, to].
    in_range_earnings = [row for row in earnings if date_from <= row.date_from <= date_to]
    if not in_range_earnings:
        raise ApiError(
            "NO_EARNINGS",
            "No confirmed earnings found in the selected date range.",
            status_code=422,
            details={"from": date_from.isoformat(), "to": date_to.isoformat()},
        )

    in_range_expenses = [row for row in expenses if date_from <= row.spent_on <= date_to]

    total_earnings = sum((_to_decimal(row.amount_inr) for row in in_range_earnings), Decimal(0))
    total_expenses = sum((_to_decimal(row.amount_inr) for row in in_range_expenses), Decimal(0))
    net_earnings = total_earnings - total_expenses

    trips = sum((row.trips or 0) for row in in_range_earnings)
    rows_with_hours = [row for row in in_range_earnings if row.online_hours is not None]
    total_hours = sum((_to_decimal(row.online_hours) for row in rows_with_hours), Decimal(0))

    true_hourly = _round2(net_earnings / total_hours) if total_hours > 0 else None
    # Match JavaScript Math.round (half-up) used by core-api /summary.
    coverage_pct = int(
        (Decimal(len(rows_with_hours)) * 100 / Decimal(len(in_range_earnings))).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )

    platform_totals: dict[str, Decimal] = defaultdict(lambda: Decimal(0))
    month_totals: dict[str, Decimal] = defaultdict(lambda: Decimal(0))
    for row in in_range_earnings:
        amount = _to_decimal(row.amount_inr)
        platform_totals[row.platform] += amount
        month_totals[row.date_from.strftime("%Y-%m")] += amount

    by_platform = [
        {"platform": platform, "earningsInr": _round2(amount)}
        for platform, amount in sorted(
            platform_totals.items(),
            key=lambda item: (-item[1], item[0]),
        )
    ]
    by_month = [
        {"month": month, "earningsInr": _round2(amount)}
        for month, amount in sorted(month_totals.items())
    ]

    return {
        "range": {"from": date_from.isoformat(), "to": date_to.isoformat()},
        "totals": {
            "earningsInr": _round2(total_earnings),
            "expensesInr": _round2(total_expenses),
            "netInr": _round2(net_earnings),
            "trips": trips,
            "onlineHours": _round2(total_hours),
            "trueHourlyInr": true_hourly,
            "coveragePct": coverage_pct,
        },
        "byPlatform": by_platform,
        "byMonth": by_month,
        "entriesCount": len(in_range_earnings),
    }
