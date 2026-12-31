"""Internal DRF API endpoints for pooled insights recompute and queries."""

from datetime import date

from django.db.models import QuerySet
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import ApiError
from core.permissions import HasInternalKey
from insights.jobs import recompute_pool_stats
from insights.models import PoolStat
from insights.queries import MIN_CONTRIBUTORS

DEFAULT_MONTHS = 6
MAX_MONTHS = 36


def _subtract_months(year: int, month: int, delta: int) -> date:
    total = (year * 12 + (month - 1)) - delta
    return date(total // 12, (total % 12) + 1, 1)


def _parse_months(raw: str | None) -> int:
    if raw is None or not raw.strip():
        return DEFAULT_MONTHS
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ApiError("VALIDATION_ERROR", "months must be an integer.", status_code=422) from exc
    if value < 1 or value > MAX_MONTHS:
        raise ApiError(
            "VALIDATION_ERROR",
            f"months must be between 1 and {MAX_MONTHS}.",
            status_code=422,
        )
    return value


def query_pool_stats(
    *,
    platform: str | None = None,
    area: str | None = None,
    months: int = DEFAULT_MONTHS,
) -> QuerySet[PoolStat]:
    """Query qualifying pooled insight buckets with defense-in-depth >= 10 filter."""
    qs = PoolStat.objects.filter(contributors__gte=MIN_CONTRIBUTORS)
    if platform:
        qs = qs.filter(platform=platform.strip().lower())
    if area:
        qs = qs.filter(area_code=area.strip().lower())

    latest = qs.order_by("-month").values_list("month", flat=True).first()
    if latest is not None:
        cutoff = _subtract_months(latest.year, latest.month, months - 1)
        qs = qs.filter(month__gte=cutoff)
    return qs.order_by("-month", "-median_hourly_inr", "platform", "area_code")


def serialize_pool_stat(stat: PoolStat) -> dict[str, str | float | int]:
    return {
        "platform": stat.platform,
        "area": stat.area_code,
        "month": stat.month.strftime("%Y-%m"),
        "medianHourlyInr": float(stat.median_hourly_inr),
        "contributors": stat.contributors,
    }


class PoolStatsJobView(APIView):
    """POST /internal/jobs/pool-stats — called nightly by GitHub Actions."""

    permission_classes = (HasInternalKey,)

    def post(self, _request: Request) -> Response:
        result = recompute_pool_stats()
        return Response(result)


class InsightsListView(APIView):
    """GET /internal/insights?platform=&area=&months= — aggregated pay medians only."""

    permission_classes = (HasInternalKey,)

    def get(self, request: Request) -> Response:
        platform = request.query_params.get("platform")
        area = request.query_params.get("area")
        months = _parse_months(request.query_params.get("months"))
        stats = query_pool_stats(platform=platform, area=area, months=months)
        return Response([serialize_pool_stat(stat) for stat in stats])
