import base64
import re
import zlib

from statements.digest import make_verify_code, mask_worker_name, pdf_digest
from statements.pdf import DISCLAIMER_TEXT, format_inr, render_statement_pdf


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Decode ReportLab streams (ASCII85 + FlateDecode) and extract literal PDF text."""
    raw_streams: list[bytes] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\n?endstream", pdf_bytes, flags=re.DOTALL):
        data = match.group(1).strip()
        try:
            raw_streams.append(zlib.decompress(data))
            continue
        except zlib.error:
            pass
        try:
            a85_data = data if data.startswith(b"<~") else b"<~" + data
            decoded = base64.a85decode(a85_data, adobe=True)
            raw_streams.append(zlib.decompress(decoded))
        except (ValueError, zlib.error):
            continue

    parts: list[str] = []
    for stream in raw_streams:
        for literal in re.findall(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)", stream):
            parts.append(
                literal.replace(rb"\(", b"(")
                .replace(rb"\)", b")")
                .replace(rb"\\", b"\\")
                .decode("latin-1", errors="ignore")
            )
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


def _sample_snapshot() -> dict:
    return {
        "statementId": "11111111-1111-4111-8111-111111111111",
        "generatedAt": "2027-01-31T10:00:00Z",
        "worker": {"name": "Ravi K.", "phoneLast4": "4821", "city": "Hyderabad"},
        "range": {"from": "2026-12-01", "to": "2026-12-31"},
        "totals": {
            "earningsInr": 41250.5,
            "expensesInr": 9800.0,
            "netInr": 31450.5,
            "trips": 612,
            "onlineHours": 178.5,
            "trueHourlyInr": 176.19,
            "coveragePct": 92,
        },
        "byPlatform": [{"platform": "swiggy", "earningsInr": 25100.0}],
        "byMonth": [{"month": "2026-12", "earningsInr": 41250.5}],
        "entriesCount": 54,
    }


def test_digest_and_masking_helpers():
    code = make_verify_code()
    assert len(code) >= 12
    assert code != make_verify_code()
    assert len(pdf_digest(b"hello")) == 64
    assert mask_worker_name("Ravi Kumar") == "Ravi K."
    assert mask_worker_name("Ravi") == "Ravi"
    assert mask_worker_name(None) == "GigLedger Worker"
    assert format_inr(41250.5) == "Rs. 41,250.50"
    assert format_inr(-200) == "-Rs. 200.00"
    assert format_inr(None) == "N/A"


def test_render_statement_pdf_contains_disclaimer_and_uses_rs():
    pdf_bytes = render_statement_pdf(_sample_snapshot(), "VERIFY123456")
    assert pdf_bytes.startswith(b"%PDF-")
    text = _extract_pdf_text(pdf_bytes)
    assert "Income Statement (self-reported)" in text
    assert DISCLAIMER_TEXT in text
    assert "Rs. 41,250.50" in text
    assert "VERIFY123456" in text
    assert "verified income" not in text.lower()
    assert "₹" not in text


def test_render_statement_pdf_handles_missing_worker_and_null_hourly_rate():
    snap = _sample_snapshot()
    snap["worker"] = {"name": "GigLedger Worker", "phoneLast4": None, "city": None}
    snap["totals"]["trueHourlyInr"] = None
    pdf_bytes = render_statement_pdf(snap, "NOHOURS12345")
    assert pdf_bytes.startswith(b"%PDF-")
    text = _extract_pdf_text(pdf_bytes)
    assert "N/A" in text
    assert "NOHOURS12345" in text


def test_render_statement_pdf_escapes_special_characters():
    snap = _sample_snapshot()
    snap["worker"] = {"name": "A & B <test>", "phoneLast4": "1234", "city": "Hyder<abad>"}
    pdf_bytes = render_statement_pdf(snap, "SAFE12345678")
    assert pdf_bytes.startswith(b"%PDF-")
