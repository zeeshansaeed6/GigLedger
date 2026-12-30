"""Statement snapshot builder, read-only view queries, and persistence service."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from django.db import IntegrityError

from core.db import run_with_db_retry
from core.errors import ApiError
from statements.calc import (
    EarningRow,
    ExpenseRow,
    calculate_statement,
    validate_statement_range,
)
from statements.digest import make_verify_code, mask_worker_name, pdf_digest
from statements.models import EarningsConfirmedView, ExpensesView, Statement
from statements.pdf import render_statement_pdf
from statements.qr import build_verify_url, make_qr_png_bytes

MAX_WORKER_FIELD_LENGTH = 100


def _sanitize_phone_last4(raw_phone: str | None) -> str | None:
    if not raw_phone:
        return None
    digits = "".join(ch for ch in raw_phone if ch.isdigit())
    if len(digits) < 4:
        return None
    return digits[-4:]


def _truncate_text(value: object, max_length: int = MAX_WORKER_FIELD_LENGTH) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    return cleaned[:max_length]


def build_snapshot(
    *,
    statement_id: uuid.UUID,
    generated_at: datetime,
    calculated: dict[str, Any],
    worker: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble the immutable statement snapshot stored alongside the PDF."""
    raw_worker = worker or {}
    worker_block = {
        "name": mask_worker_name(_truncate_text(raw_worker.get("name"))),
        "phoneLast4": _sanitize_phone_last4(raw_worker.get("phoneLast4")),
        "city": _truncate_text(raw_worker.get("city")),
    }
    return {
        "statementId": str(statement_id),
        "generatedAt": generated_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "worker": worker_block,
        "range": calculated["range"],
        "totals": calculated["totals"],
        "byPlatform": calculated["byPlatform"],
        "byMonth": calculated["byMonth"],
        "entriesCount": calculated["entriesCount"],
    }


def fetch_rows_for_user(
    user_id: uuid.UUID,
    date_from: date,
    date_to: date,
) -> tuple[list[EarningRow], list[ExpenseRow]]:
    """Read confirmed earnings and expenses strictly via the unmanaged read-only views."""

    def _query() -> tuple[list[EarningRow], list[ExpenseRow]]:
        earnings = [
            EarningRow(
                platform=row.platform,
                date_from=row.date_from,
                date_to=row.date_to,
                amount_inr=row.amount_inr,
                trips=row.trips,
                online_hours=row.online_hours,
                incentives_inr=row.incentives_inr,
            )
            for row in EarningsConfirmedView.objects.filter(
                user_id=user_id,
                date_from__gte=date_from,
                date_from__lte=date_to,
            )
        ]
        expenses = [
            ExpenseRow(
                category=row.category,
                amount_inr=row.amount_inr,
                spent_on=row.spent_on,
            )
            for row in ExpensesView.objects.filter(
                user_id=user_id,
                spent_on__gte=date_from,
                spent_on__lte=date_to,
            )
        ]
        return earnings, expenses

    return run_with_db_retry(_query)


def create_statement_for_user(
    *,
    user_id: uuid.UUID,
    date_from: date,
    date_to: date,
    worker: dict[str, Any] | None = None,
) -> Statement:
    """Calculate, snapshot, render PDF from snapshot, hash, and persist a Statement."""
    validate_statement_range(date_from, date_to)
    earnings, expenses = fetch_rows_for_user(user_id, date_from, date_to)
    calculated = calculate_statement(earnings, expenses, date_from, date_to)

    statement_id = uuid.uuid4()
    generated_at = datetime.now(UTC)
    snapshot = build_snapshot(
        statement_id=statement_id,
        generated_at=generated_at,
        calculated=calculated,
        worker=worker,
    )

    for _ in range(5):
        verify_code = make_verify_code()
        verify_url = build_verify_url(verify_code)
        qr_png_bytes = make_qr_png_bytes(verify_url)
        pdf_bytes = render_statement_pdf(
            snapshot,
            verify_code,
            verify_url=verify_url,
            qr_png_bytes=qr_png_bytes,
        )
        sha256_hex = pdf_digest(pdf_bytes)
        try:
            return Statement.objects.create(
                id=statement_id,
                user_id=user_id,
                date_from=date_from,
                date_to=date_to,
                snapshot=snapshot,
                pdf=pdf_bytes,
                pdf_sha256=sha256_hex,
                verify_code=verify_code,
            )
        except IntegrityError:
            continue

    raise ApiError(
        "VERIFY_CODE_COLLISION",
        "Could not generate a unique verification code. Please retry.",
        status_code=500,
    )
