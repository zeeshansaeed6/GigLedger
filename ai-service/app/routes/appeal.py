from fastapi import APIRouter, Depends

from app.schemas import AppealIn
from app.security import require_internal_key

router = APIRouter(prefix="/v1/appeal", dependencies=[Depends(require_internal_key)])


@router.post("/draft")
def draft_appeal(body: AppealIn) -> dict:
    # TODO: Gemini drafter with guardrails (only provided facts, placeholders for gaps).
    return {
        "language": body.language,
        "letter": "[TODO appeal draft]",
        "note": "This is a draft, not legal advice.",
    }
