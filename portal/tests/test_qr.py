from statements.pdf import render_statement_pdf
from statements.qr import build_verify_url, make_qr_png_bytes


def test_build_verify_url_strips_trailing_slash():
    assert (
        build_verify_url("ABC123", base_url="https://portal.example/")
        == "https://portal.example/verify/ABC123"
    )


def test_make_qr_png_bytes_produces_valid_png():
    png = make_qr_png_bytes("https://portal.example/verify/ABC123")
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(png) > 100


def test_render_statement_pdf_embeds_qr_and_url():
    snapshot = {
        "statementId": "11111111-1111-4111-8111-111111111111",
        "generatedAt": "2027-01-31T10:00:00Z",
        "worker": {"name": "Ravi K.", "phoneLast4": "4821", "city": "Hyderabad"},
        "range": {"from": "2026-12-01", "to": "2026-12-31"},
        "totals": {
            "earningsInr": 1000.0,
            "expensesInr": 200.0,
            "netInr": 800.0,
            "trips": 10,
            "onlineHours": 5.0,
            "trueHourlyInr": 160.0,
            "coveragePct": 100,
        },
        "byPlatform": [{"platform": "swiggy", "earningsInr": 1000.0}],
        "byMonth": [{"month": "2026-12", "earningsInr": 1000.0}],
        "entriesCount": 1,
    }
    url = build_verify_url("QRCODE123456", base_url="https://portal.example")
    qr_png = make_qr_png_bytes(url)
    pdf_without_qr = render_statement_pdf(snapshot, "QRCODE123456")
    pdf_with_qr = render_statement_pdf(
        snapshot,
        "QRCODE123456",
        verify_url=url,
        qr_png_bytes=qr_png,
    )
    assert pdf_with_qr.startswith(b"%PDF-")
    assert len(pdf_with_qr) > len(pdf_without_qr)
