"""Public lender verification views with rate limiting and PDF hash comparison."""

import hashlib
import secrets
from typing import Any

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from core.rate_limit import is_rate_limited
from statements.models import Statement
from statements.pdf import DISCLAIMER_TEXT, format_inr

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
VERIFY_RATE_LIMIT = 30
VERIFY_RATE_WINDOW_SECONDS = 60
VERIFY_CSP = (
    "default-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self' https://unpkg.com; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


def _apply_verify_headers(response: HttpResponse) -> HttpResponse:
    response["X-Frame-Options"] = "DENY"
    response["Content-Security-Policy"] = VERIFY_CSP
    # same-origin keeps the Origin header intact on non-JS form POSTs (Django CSRF).
    response["Referrer-Policy"] = "same-origin"
    response["Cache-Control"] = "no-store"
    return response


def _render_verify_error(
    request: HttpRequest,
    *,
    title: str,
    message: str,
    status_code: int,
) -> HttpResponse:
    response = render(
        request,
        "verify/error.html",
        {"error_title": title, "error_message": message, "disclaimer": DISCLAIMER_TEXT},
        status=status_code,
    )
    return _apply_verify_headers(response)


def _render_check_partial(
    request: HttpRequest,
    *,
    label: str,
    message: str,
    result_status: str = "error",
) -> HttpResponse:
    """Return HTTP 200 partial so HTMX 2 swaps error messages into #check-result."""
    response = render(
        request,
        "verify/_check_result.html",
        {"check_result": {"status": result_status, "label": label, "message": message}},
        status=200,
    )
    return _apply_verify_headers(response)


def _build_verify_context(
    statement: Statement,
    *,
    check_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build privacy-safe template context (no phone number, no full name)."""
    snapshot = statement.snapshot if isinstance(statement.snapshot, dict) else {}
    worker = snapshot.get("worker") or {}
    totals = snapshot.get("totals") or {}
    date_range = snapshot.get("range") or {}

    return {
        "verify_code": statement.verify_code,
        "is_revoked": statement.is_revoked,
        "revoked_at": statement.revoked_at,
        "generated_at": snapshot.get("generatedAt") or statement.created_at.isoformat(),
        "worker_name": worker.get("name") or "GigLedger Worker",
        "worker_city": worker.get("city"),
        "date_from": date_range.get("from") or statement.date_from.isoformat(),
        "date_to": date_range.get("to") or statement.date_to.isoformat(),
        "earnings_display": format_inr(totals.get("earningsInr")),
        "expenses_display": format_inr(totals.get("expensesInr")),
        "net_display": format_inr(totals.get("netInr")),
        "trips": totals.get("trips"),
        "online_hours": totals.get("onlineHours"),
        "true_hourly_display": format_inr(totals.get("trueHourlyInr")),
        "coverage_pct": totals.get("coveragePct"),
        "disclaimer": DISCLAIMER_TEXT,
        "max_upload_mb": MAX_UPLOAD_BYTES // (1024 * 1024),
        "check_result": check_result,
    }


def _hash_uploaded_file(uploaded_file: Any) -> str:
    hasher = hashlib.sha256()
    for chunk in uploaded_file.chunks(chunk_size=65536):
        hasher.update(chunk)
    return hasher.hexdigest()


@require_GET
def verify_detail(request: HttpRequest, code: str) -> HttpResponse:
    """GET /verify/<code> — public summary of a self-reported statement."""
    if is_rate_limited(
        request,
        scope="verify",
        limit=VERIFY_RATE_LIMIT,
        window_seconds=VERIFY_RATE_WINDOW_SECONDS,
    ):
        return _render_verify_error(
            request,
            title="Too many requests",
            message="Please wait a minute before checking this statement again.",
            status_code=429,
        )

    statement = Statement.objects.defer("pdf").filter(verify_code=code).first()
    if statement is None:
        return _render_verify_error(
            request,
            title="Statement not found",
            message="No statement matches this verification code.",
            status_code=404,
        )

    response = render(request, "verify/detail.html", _build_verify_context(statement))
    return _apply_verify_headers(response)


@require_POST
def verify_check(request: HttpRequest, code: str) -> HttpResponse:
    """POST /verify/<code>/check — hash uploaded PDF and compare with stored SHA-256."""
    is_htmx = request.headers.get("HX-Request") == "true"

    if is_rate_limited(
        request,
        scope="verify",
        limit=VERIFY_RATE_LIMIT,
        window_seconds=VERIFY_RATE_WINDOW_SECONDS,
    ):
        message = "Please wait a minute before uploading another file."
        if is_htmx:
            return _render_check_partial(request, label="too many requests", message=message)
        return _render_verify_error(
            request,
            title="Too many requests",
            message=message,
            status_code=429,
        )

    statement = Statement.objects.defer("pdf").filter(verify_code=code).first()
    if statement is None:
        message = "No statement matches this verification code."
        if is_htmx:
            return _render_check_partial(request, label="not found", message=message)
        return _render_verify_error(
            request,
            title="Statement not found",
            message=message,
            status_code=404,
        )

    if statement.is_revoked:
        result = {
            "status": "revoked",
            "label": "not valid",
            "message": "This statement has been withdrawn by the worker.",
        }
        template_name = "verify/_check_result.html" if is_htmx else "verify/detail.html"
        response = render(
            request,
            template_name,
            _build_verify_context(statement, check_result=result),
        )
        return _apply_verify_headers(response)

    uploaded = request.FILES.get("file")
    if uploaded is None:
        message = "Please choose a PDF file to compare."
        if is_htmx:
            return _render_check_partial(request, label="error", message=message)
        result = {"status": "error", "label": "error", "message": message}
        response = render(
            request,
            "verify/detail.html",
            _build_verify_context(statement, check_result=result),
            status=400,
        )
        return _apply_verify_headers(response)

    if uploaded.size > MAX_UPLOAD_BYTES:
        message = "File is too large. Maximum allowed size is 5 MB."
        if is_htmx:
            return _render_check_partial(request, label="error", message=message)
        result = {"status": "error", "label": "error", "message": message}
        response = render(
            request,
            "verify/detail.html",
            _build_verify_context(statement, check_result=result),
            status=413,
        )
        return _apply_verify_headers(response)

    uploaded_digest = _hash_uploaded_file(uploaded)
    if secrets.compare_digest(uploaded_digest.encode(), statement.pdf_sha256.encode()):
        result = {
            "status": "match",
            "label": "matches",
            "message": "This PDF matches the exact file originally generated by GigLedger.",
        }
    else:
        result = {
            "status": "mismatch",
            "label": "does not match",
            "message": (
                "This PDF does not match the file originally generated by GigLedger. "
                "It may have been altered."
            ),
        }

    template_name = "verify/_check_result.html" if is_htmx else "verify/detail.html"
    response = render(
        request,
        template_name,
        _build_verify_context(statement, check_result=result),
    )
    return _apply_verify_headers(response)
