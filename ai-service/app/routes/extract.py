import json
from pathlib import Path

from fastapi import APIRouter, Depends

from app.schemas import ExtractedEarning, NotificationIn
from app.security import require_internal_key

router = APIRouter(prefix="/v1/extract", dependencies=[Depends(require_internal_key)])
FIXTURE = Path(__file__).resolve().parents[3] / "docs" / "fixtures" / "extracted-earning.json"


def _stub() -> ExtractedEarning:
    return ExtractedEarning(**json.loads(FIXTURE.read_text(encoding="utf-8")))


@router.post("/screenshot", response_model=ExtractedEarning)
def extract_screenshot() -> ExtractedEarning:
    # TODO: accept the image, call Gemini, return real draft.
    return _stub()


@router.post("/notification", response_model=ExtractedEarning)
def extract_notification(body: NotificationIn) -> ExtractedEarning:
    # TODO: rules first, then model.
    return _stub()
