import secrets

from fastapi import Header, HTTPException

from app.config import settings


def require_internal_key(x_internal_key: str = Header(default="")) -> None:
    if not secrets.compare_digest(x_internal_key.encode(), settings.ai_internal_key.encode()):
        raise HTTPException(
            status_code=401,
            detail={"error": {"code": "UNAUTHORIZED", "message": "Invalid key", "details": {}}},
        )
