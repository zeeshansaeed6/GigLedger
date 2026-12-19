import json
import time
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Form, UploadFile

from app.config import settings
from app.errors import ApiError
from app.schemas import ExtractedEarning, NotificationIn, Platform
from app.security import require_internal_key
from app.services.logs import schedule_extraction_log
from app.services.rate_limit import enforce_rate_limit

router = APIRouter(
    prefix="/v1/extract",
    dependencies=[Depends(require_internal_key), Depends(enforce_rate_limit)],
)
FIXTURE = Path(__file__).resolve().parents[3] / "docs" / "fixtures" / "extracted-earning.json"
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png"}


def _stub() -> ExtractedEarning:
    return ExtractedEarning(**json.loads(FIXTURE.read_text(encoding="utf-8")))


@router.post("/screenshot", response_model=ExtractedEarning)
async def extract_screenshot(
    background_tasks: BackgroundTasks,
    image: UploadFile,
    hint_platform: Annotated[Platform | None, Form()] = None,
) -> ExtractedEarning:
    started = time.monotonic()
    # TODO(phase-3): verify JPEG/PNG magic bytes in addition to Content-Type.
    if image.content_type not in ALLOWED_IMAGE_TYPES:
        raise ApiError(
            code="UNSUPPORTED_MEDIA_TYPE",
            message="Image must be JPEG or PNG",
            status_code=415,
            details={"contentType": image.content_type},
        )

    max_bytes = settings.max_image_mb * 1024 * 1024
    data = await image.read(max_bytes + 1)
    if len(data) == 0:
        raise ApiError(
            code="EMPTY_IMAGE",
            message="Uploaded image is empty",
            status_code=400,
        )
    if len(data) > max_bytes:
        raise ApiError(
            code="IMAGE_TOO_LARGE",
            message=f"Image exceeds {settings.max_image_mb} MB limit",
            status_code=413,
            details={"maxMb": settings.max_image_mb},
        )

    # Phase 1 stub: returns contract fixture; Phase 3 wires Gemini + validators + cache.
    draft = _stub()
    if hint_platform is not None and draft.platform is None:
        draft.platform = hint_platform
    schedule_extraction_log(
        background_tasks, "screenshot", draft.model, draft.promptVersion, started, "stub"
    )
    return draft


@router.post("/notification", response_model=ExtractedEarning)
def extract_notification(
    body: NotificationIn, background_tasks: BackgroundTasks
) -> ExtractedEarning:
    started = time.monotonic()
    # Phase 1 stub: returns contract fixture; Phase 5 wires rules + LLM fallback.
    draft = _stub()
    schedule_extraction_log(
        background_tasks, "notification", draft.model, draft.promptVersion, started, "stub"
    )
    return draft
