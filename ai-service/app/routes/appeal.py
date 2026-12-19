import time

from fastapi import APIRouter, BackgroundTasks, Depends

from app.schemas import AppealIn, AppealOut
from app.security import require_internal_key
from app.services.logs import schedule_extraction_log
from app.services.rate_limit import enforce_rate_limit

router = APIRouter(
    prefix="/v1/appeal",
    dependencies=[Depends(require_internal_key), Depends(enforce_rate_limit)],
)


@router.post("/draft", response_model=AppealOut)
def draft_appeal(body: AppealIn, background_tasks: BackgroundTasks) -> AppealOut:
    started = time.monotonic()
    # Phase 1 stub: Phase 6 wires Gemini drafter with guardrails.
    result = AppealOut(
        subject=f"Request to review account status ({body.platform})",
        body=(
            "Dear Support Team,\n\n"
            f"I am writing regarding my {body.platform} partner account "
            "(Partner ID: [Partner ID]). "
            "Please review my account and share the specific reason in writing.\n\n"
            "Thank you."
        ),
        placeholders=["[Partner ID]"],
        disclaimer="This is a draft to help you write your own request. It is not legal advice.",
        model="stub",
        promptVersion="stub",
    )
    schedule_extraction_log(
        background_tasks, "appeal", result.model, result.promptVersion, started, "stub"
    )
    return result
