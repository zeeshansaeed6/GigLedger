"""Mobile-first WebView pages scoped strictly to the session worker ID."""

import uuid

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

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
    """GET /m/insights — placeholder shell until Phase 6 pooled insights lands."""
    return render(request, "m/insights_placeholder.html")
