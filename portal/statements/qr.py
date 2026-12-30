"""QR code generation for public statement verification links."""

from io import BytesIO

import qrcode
from django.conf import settings


def build_verify_url(verify_code: str, base_url: str | None = None) -> str:
    """Build the public verification URL embedded in statement PDFs."""
    root = (base_url if base_url is not None else settings.PUBLIC_BASE_URL).rstrip("/")
    return f"{root}/verify/{verify_code}"


def make_qr_png_bytes(url: str) -> bytes:
    """Render a crisp QR code PNG encoding the given verification URL."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0D4F56", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
