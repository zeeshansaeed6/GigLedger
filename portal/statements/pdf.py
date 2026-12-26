"""Bank-ready self-reported income statement PDF generator using ReportLab."""

from html import escape
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DISCLAIMER_TEXT = (
    "Self-reported by the worker from screenshots and notifications they uploaded. "
    "Not verified by any platform."
)

TEAL = colors.HexColor("#0D4F56")
ORANGE = colors.HexColor("#D95B26")
SLATE_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
TEXT_DARK = colors.HexColor("#0F172A")
TEXT_MUTED = colors.HexColor("#475569")


def format_inr(amount: float | int | None) -> str:
    """Format INR using ASCII 'Rs.' so Helvetica never renders a missing rupee glyph."""
    if amount is None:
        return "N/A"
    sign = "-" if amount < 0 else ""
    return f"{sign}Rs. {abs(float(amount)):,.2f}"


def _build_table_style(header_bg: colors.Color = TEAL) -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), header_bg),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("TEXTCOLOR", (0, 1), (-1, -1), TEXT_DARK),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_BG]),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ]
    )


def render_statement_pdf(
    snapshot: dict[str, Any],
    verify_code: str,
    *,
    verify_url: str | None = None,
    qr_png_bytes: bytes | None = None,
) -> bytes:
    """Render statement PDF strictly from the stored snapshot (never recalculates)."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="GigLedger Income Statement (self-reported)",
        author="GigLedger",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "GLTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=TEAL,
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "GLSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=11,
        textColor=ORANGE,
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "GLHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        textColor=TEAL,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "GLBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        textColor=TEXT_DARK,
        leading=14,
    )
    disclaimer_style = ParagraphStyle(
        "GLDisclaimer",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=TEXT_MUTED,
        leading=13,
    )

    worker = snapshot.get("worker") or {}
    date_range = snapshot["range"]
    totals = snapshot["totals"]

    story: list[Any] = [
        Paragraph("GigLedger", title_style),
        Paragraph("Income Statement (self-reported)", subtitle_style),
        Paragraph(
            f"<b>Statement ID:</b> {snapshot['statementId']}<br/>"
            f"<b>Generated at:</b> {snapshot['generatedAt']}",
            body_style,
        ),
        Spacer(1, 8),
    ]

    worker_lines = [f"<b>Worker:</b> {escape(worker.get('name') or 'GigLedger Worker')}"]
    if worker.get("city"):
        worker_lines.append(f"<b>City:</b> {escape(str(worker['city']))}")
    if worker.get("phoneLast4"):
        worker_lines.append(f"<b>Phone (last 4 digits):</b> {escape(str(worker['phoneLast4']))}")
    worker_lines.append(f"<b>Date range:</b> {date_range['from']} to {date_range['to']}")
    worker_box = Table([[Paragraph("<br/>".join(worker_lines), body_style)]], colWidths=[174 * mm])
    worker_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(worker_box)

    story.append(Paragraph("Summary", heading_style))
    summary_rows = [
        ["Metric", "Value"],
        ["Confirmed earnings", format_inr(totals["earningsInr"])],
        ["Expenses", format_inr(totals["expensesInr"])],
        ["Net earnings", format_inr(totals["netInr"])],
        ["Trips", str(totals["trips"])],
        ["Online hours", f"{float(totals['onlineHours']):.2f} hrs"],
        ["True hourly rate", format_inr(totals["trueHourlyInr"])],
        ["Hours coverage", f"{totals['coveragePct']}%"],
        ["Entries counted", str(snapshot["entriesCount"])],
    ]
    summary_table = Table(summary_rows, colWidths=[104 * mm, 70 * mm])
    summary_table.setStyle(_build_table_style())
    story.append(summary_table)

    story.append(Paragraph("Earnings by platform", heading_style))
    platform_rows = [["Platform", "Earnings (INR)"]]
    for item in snapshot["byPlatform"]:
        platform_rows.append([str(item["platform"]).title(), format_inr(item["earningsInr"])])
    platform_table = Table(platform_rows, colWidths=[104 * mm, 70 * mm])
    platform_table.setStyle(_build_table_style())
    story.append(platform_table)

    story.append(Paragraph("Earnings by month", heading_style))
    month_rows = [["Month", "Earnings (INR)"]]
    for item in snapshot["byMonth"]:
        month_rows.append([str(item["month"]), format_inr(item["earningsInr"])])
    month_table = Table(month_rows, colWidths=[104 * mm, 70 * mm])
    month_table.setStyle(_build_table_style())
    story.append(month_table)

    story.append(Paragraph("Verification", heading_style))
    verify_lines = [f"<b>Verify code:</b> {escape(verify_code)}"]
    if verify_url:
        verify_lines.append(f"<b>Verify URL:</b> {escape(verify_url)}")
    verify_text = Paragraph("<br/>".join(verify_lines), body_style)
    if qr_png_bytes:
        qr_img = Image(BytesIO(qr_png_bytes), width=28 * mm, height=28 * mm)
        verify_block = Table([[qr_img, verify_text]], colWidths=[32 * mm, 142 * mm])
        verify_block.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(verify_block)
    else:
        story.append(verify_text)

    story.append(Spacer(1, 14))
    disclaimer_box = Table([[Paragraph(DISCLAIMER_TEXT, disclaimer_style)]], colWidths=[174 * mm])
    disclaimer_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                ("LINEABOVE", (0, 0), (-1, 0), 1.5, ORANGE),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(disclaimer_box)

    doc.build(story)
    return buf.getvalue()
