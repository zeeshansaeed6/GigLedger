"""Image validation (magic bytes) and in-memory cleaning with Pillow."""

import io

from PIL import Image, ImageOps, UnidentifiedImageError

from app.errors import ApiError

JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_IMAGE_SIDE = 1600
Image.MAX_IMAGE_PIXELS = 25_000_000


def verify_image_magic_bytes(data: bytes) -> str:
    """Verify JPEG or PNG magic bytes and return the detected MIME type."""
    if data.startswith(JPEG_MAGIC):
        return "image/jpeg"
    if data.startswith(PNG_MAGIC):
        return "image/png"
    raise ApiError(
        code="UNSUPPORTED_MEDIA_TYPE",
        message="File signature is not a valid JPEG or PNG",
        status_code=415,
    )


def clean_image(data: bytes, max_side: int = MAX_IMAGE_SIDE) -> tuple[bytes, str]:
    """Strip EXIF/metadata, convert to RGB, and resize longest side in memory."""
    verify_image_magic_bytes(data)

    try:
        with Image.open(io.BytesIO(data)) as img:
            img.load()
            transposed = ImageOps.exif_transpose(img)
            rgb = transposed.convert("RGB")
            width, height = rgb.size
            longest = max(width, height)
            if longest > max_side:
                scale = max_side / float(longest)
                new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
                rgb = rgb.resize(new_size, Image.Resampling.LANCZOS)

            out = io.BytesIO()
            rgb.save(out, format="JPEG", quality=90, optimize=True)
            return out.getvalue(), "image/jpeg"
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError) as exc:
        raise ApiError(
            code="UNSUPPORTED_MEDIA_TYPE",
            message="Uploaded file is not a valid or safe image",
            status_code=415,
        ) from exc
