from fastapi import APIRouter

from app.config import settings
from app.schemas import HealthOut

router = APIRouter()


@router.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    return HealthOut(
        status="ok",
        model=settings.gemini_model or "unconfigured",
    )
