import time

from fastapi import APIRouter, BackgroundTasks, Depends

from app.schemas import AppealIn, AppealOut
from app.security import require_internal_key
from app.services.appeal import draft_appeal_letter
from app.services.logs import schedule_extraction_log
from app.services.rate_limit import enforce_rate_limit

router = APIRouter(
    prefix="/v1/appeal",
    dependencies=[Depends(require_internal_key), Depends(enforce_rate_limit)],
)


@router.post("/draft", response_model=AppealOut)
async def draft_appeal(body: AppealIn, background_tasks: BackgroundTasks) -> AppealOut:
    started = time.monotonic()
    result, status = await draft_appeal_letter(body)
    schedule_extraction_log(
        background_tasks, "appeal", result.model, result.promptVersion, started, status
    )
    return result
