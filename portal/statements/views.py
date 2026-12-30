"""Internal DRF API endpoints for statement generation, listing, and PDF streaming."""

import uuid
from datetime import date

from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import ApiError
from core.permissions import HasInternalKey
from statements.models import Statement
from statements.service import create_statement_for_user

MAX_STATEMENTS_LIST = 50


def _parse_uuid(value: object, field_name: str) -> uuid.UUID:
    if not isinstance(value, str) or not value.strip():
        raise ApiError("VALIDATION_ERROR", f"{field_name} is required.", status_code=422)
    try:
        return uuid.UUID(value.strip())
    except ValueError as exc:
        raise ApiError(
            "VALIDATION_ERROR",
            f"{field_name} must be a valid UUID.",
            status_code=422,
        ) from exc


def _parse_iso_date(value: object, field_name: str) -> date:
    if not isinstance(value, str) or not value.strip():
        raise ApiError("VALIDATION_ERROR", f"{field_name} is required.", status_code=422)
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ApiError(
            "VALIDATION_ERROR",
            f"{field_name} must be an ISO 8601 date (YYYY-MM-DD).",
            status_code=422,
        ) from exc


def _serialize_statement_summary(statement: Statement) -> dict[str, str | None]:
    return {
        "statementId": str(statement.id),
        "from": statement.date_from.isoformat(),
        "to": statement.date_to.isoformat(),
        "verifyCode": statement.verify_code,
        "pdfSha256": statement.pdf_sha256,
        "createdAt": statement.created_at.isoformat(),
        "revokedAt": statement.revoked_at.isoformat() if statement.revoked_at else None,
    }


class StatementListCreateView(APIView):
    """POST /internal/statements and GET /internal/statements?userId=<uuid>."""

    permission_classes = (HasInternalKey,)

    def post(self, request: Request) -> Response:
        data = request.data if isinstance(request.data, dict) else {}
        user_id = _parse_uuid(data.get("userId"), "userId")
        date_from = _parse_iso_date(data.get("from"), "from")
        date_to = _parse_iso_date(data.get("to"), "to")
        worker = data.get("worker")
        if worker is not None and not isinstance(worker, dict):
            raise ApiError("VALIDATION_ERROR", "worker must be an object.", status_code=422)

        statement = create_statement_for_user(
            user_id=user_id,
            date_from=date_from,
            date_to=date_to,
            worker=worker,
        )
        return Response(
            {
                "statementId": str(statement.id),
                "verifyCode": statement.verify_code,
                "pdfSha256": statement.pdf_sha256,
            },
            status=status.HTTP_201_CREATED,
        )

    def get(self, request: Request) -> Response:
        user_id = _parse_uuid(request.query_params.get("userId"), "userId")
        statements = (
            Statement.objects.filter(user_id=user_id)
            .defer("pdf", "snapshot")
            .order_by("-created_at", "-id")[:MAX_STATEMENTS_LIST]
        )
        return Response({"items": [_serialize_statement_summary(stmt) for stmt in statements]})


class StatementPdfView(APIView):
    """GET /internal/statements/<id>/pdf?userId=<uuid> (ownership-checked PDF stream)."""

    permission_classes = (HasInternalKey,)

    def get(self, request: Request, statement_id: uuid.UUID) -> HttpResponse:
        user_id = _parse_uuid(request.query_params.get("userId"), "userId")
        statement = Statement.objects.filter(id=statement_id, user_id=user_id).first()
        if statement is None:
            raise ApiError("NOT_FOUND", "Statement not found.", status_code=404)

        response = HttpResponse(bytes(statement.pdf), content_type="application/pdf")
        filename = f"gigledger-statement-{statement.id}.pdf"
        response["Content-Disposition"] = f'inline; filename="{filename}"'
        response["X-Content-Type-Options"] = "nosniff"
        return response


class StatementRevokeView(APIView):
    """POST /internal/statements/<id>/revoke — idempotently mark a statement withdrawn."""

    permission_classes = (HasInternalKey,)

    def post(self, request: Request, statement_id: uuid.UUID) -> Response:
        data = request.data if isinstance(request.data, dict) else {}
        user_id = _parse_uuid(data.get("userId"), "userId")
        statement = (
            Statement.objects.defer("pdf", "snapshot")
            .filter(id=statement_id, user_id=user_id)
            .first()
        )
        if statement is None:
            raise ApiError("NOT_FOUND", "Statement not found.", status_code=404)

        if statement.revoked_at is None:
            statement.revoked_at = timezone.now()
            statement.save(update_fields=["revoked_at"])

        return Response(
            {
                "statementId": str(statement.id),
                "revokedAt": statement.revoked_at.isoformat(),
            }
        )
