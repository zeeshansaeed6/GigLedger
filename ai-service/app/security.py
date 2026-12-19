import secrets

from fastapi import Header

from app.config import settings
from app.errors import ApiError


def require_internal_key(x_internal_key: str = Header(default="")) -> None:
    """Validate the shared internal key using constant-time comparison."""
    if not secrets.compare_digest(x_internal_key.encode(), settings.ai_internal_key.encode()):
        raise ApiError(
            code="UNAUTHORIZED",
            message="Invalid internal key",
            status_code=401,
        )
