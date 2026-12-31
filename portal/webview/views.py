"""Mobile-first WebView pages scoped strictly to the session worker ID."""

import uuid

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from insights.models import PoolStat
from insights.queries import MIN_CONTRIBUTORS
from statements.models import Statement
from webview.auth import require_webview_session

MAX_WEBVIEW_STATEMENTS = 50


def _statement_item(statement: Statement) -> dict[str, object]:
    return {
        "id": statement.id,
        "date_from": statement.date_from.isoformat(),
        "date_to": statement.date_to.isoformat(),
        "verify_code": statement.verify_code,
        "created_at": statement.created_at,
        "is_revoked": statement.is_revoked,
        "revoked_at": statement.revoked_at,
    }


@require_GET
@require_webview_session
def statements_page(request: HttpRequest) -> HttpResponse:
    """GET /m/statements — list the signed-in worker's statements."""
    user_id: uuid.UUID = request.webview_uid  # type: ignore[attr-defined]
    rows = (
        Statement.objects.filter(user_id=user_id)
        .defer("pdf", "snapshot")
        .order_by("-created_at", "-id")[:MAX_WEBVIEW_STATEMENTS]
    )
    return render(
        request,
        "m/statements.html",
        {"statements": [_statement_item(row) for row in rows]},
    )


@require_GET
@require_webview_session
def statement_pdf_download(request: HttpRequest, statement_id: uuid.UUID) -> HttpResponse:
    """GET /m/statements/<id>/pdf — stream PDF only if owned by session user."""
    user_id: uuid.UUID = request.webview_uid  # type: ignore[attr-defined]
    statement = Statement.objects.filter(id=statement_id, user_id=user_id).first()
    if statement is None:
        raise Http404("Statement not found.")

    response = HttpResponse(bytes(statement.pdf), content_type="application/pdf")
    filename = f"gigledger-statement-{statement.id}.pdf"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_http_methods(["GET", "POST"])
@require_webview_session
def statement_revoke(request: HttpRequest, statement_id: uuid.UUID) -> HttpResponse:
    """GET shows confirmation page; POST idempotently withdraws own statement."""
    user_id: uuid.UUID = request.webview_uid  # type: ignore[attr-defined]
    statement = (
        Statement.objects.defer("pdf", "snapshot")
        .filter(id=statement_id, user_id=user_id)
        .first()
    )
    if statement is None:
        raise Http404("Statement not found.")

    if request.method == "GET":
        return render(
            request,
            "m/revoke_confirm.html",
            {"stmt": _statement_item(statement)},
        )

    if statement.revoked_at is None:
        statement.revoked_at = timezone.now()
        statement.save(update_fields=["revoked_at"])

    if request.headers.get("HX-Request") == "true":
        return render(
            request,
            "m/_statement_card.html",
            {"stmt": _statement_item(statement)},
        )
    return redirect("/m/statements")


@require_GET
@require_webview_session
def insights_page(request: HttpRequest) -> HttpResponse:
    """GET /m/insights — mobile-first pooled insights with HTMX platform/area/month filters."""
    base_qs = PoolStat.objects.filter(contributors__gte=MIN_CONTRIBUTORS)

    available_platforms = list(
        base_qs.order_by("platform").values_list("platform", flat=True).distinct()
    )
    available_areas = list(
        base_qs.order_by("area_code").values_list("area_code", flat=True).distinct()
    )
    available_months = [
        month.strftime("%Y-%m")
        for month in base_qs.order_by("-month").values_list("month", flat=True).distinct()
    ]

    selected_platform = request.GET.get("platform", "").strip().lower()
    selected_area = request.GET.get("area", "").strip().lower()
    selected_month = request.GET.get("month", "").strip()

    filtered = base_qs
    if selected_platform:
        filtered = filtered.filter(platform=selected_platform)
    if selected_area:
        filtered = filtered.filter(area_code=selected_area)
    if selected_month:
        try:
            year_str, month_str = selected_month.split("-", 1)
            filtered = filtered.filter(month__year=int(year_str), month__month=int(month_str))
        except ValueError:
            selected_month = ""

    rows = list(filtered.order_by("-month", "-median_hourly_inr", "platform", "area_code"))
    max_median = max((float(row.median_hourly_inr) for row in rows), default=0.0)
    items = [
        {
            "platform": row.platform.title(),
            "area": row.area_code,
            "month": row.month.strftime("%Y-%m"),
            "median_display": f"Rs. {float(row.median_hourly_inr):,.2f}",
            "contributors": row.contributors,
            "bar_pct": round((float(row.median_hourly_inr) / max_median) * 100)
            if max_median > 0
            else 0,
        }
        for row in rows
    ]

    context = {
        "items": items,
        "available_platforms": available_platforms,
        "available_areas": available_areas,
        "available_months": available_months,
        "selected_platform": selected_platform,
        "selected_area": selected_area,
        "selected_month": selected_month,
        "min_contributors": MIN_CONTRIBUTORS,
    }
    if request.headers.get("HX-Request") == "true":
        return render(request, "insights/_results.html", context)
    return render(request, "insights/index.html", context)
