"""Appeal letter drafter (en/hi/te) with strict fact-only guardrails."""

import json
import re
from pathlib import Path
from typing import Any

from app.config import settings
from app.schemas import AppealIn, AppealOut, Language
from app.services.gemini_client import GeminiUnavailableError, generate_json
from app.services.logs import LogStatus

PROMPT_VERSION = "appeal_v1"
PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / f"{PROMPT_VERSION}.txt"
DISCLAIMER = "This is a draft to help you write your own request. It is not legal advice."

_PLACEHOLDER_RE = re.compile(r"\[[^\[\]\n]{2,60}\]")

APPEAL_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "subject": {"type": "STRING"},
        "body": {"type": "STRING"},
        "placeholders": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["subject", "body", "placeholders"],
}

_FALLBACK_TEMPLATES: dict[Language, tuple[str, str]] = {
    "en": (
        "Request to review account status ({platform})",
        (
            "Dear {platform} Support Team,\n\n"
            "I am writing regarding my {platform} partner account (Partner ID: [Partner ID]). "
            "{summary_line}"
            "My account was affected on {occurred_on} (stated reason: {reason}).\n\n"
            "Please review my account and share the specific reason in writing. "
            "I am attaching supporting records for your review.\n\n"
            "Thank you,\n[Your Name]"
        ),
    ),
    "hi": (
        "{platform} खाते की समीक्षा के लिए अनुरोध",
        (
            "प्रिय {platform} सहायता टीम,\n\n"
            "मैं अपने {platform} पार्टनर खाते (पार्टनर आईडी: [Partner ID]) के संबंध में लिख रहा/रही हूँ। "
            "{summary_line}"
            "दिनांक {occurred_on} को मेरा खाता प्रभावित हुआ (बताया गया कारण: {reason})।\n\n"
            "कृपया मेरे खाते की समीक्षा करें और लिखित रूप में सटीक कारण साझा करें। "
            "मैं समीक्षा के लिए सहायक रिकॉर्ड संलग्न कर रहा/रही हूँ।\n\n"
            "धन्यवाद,\n[Your Name]"
        ),
    ),
    "te": (
        "{platform} ఖాతా సమీక్ష కోసం అభ్యర్థన",
        (
            "ప్రియమైన {platform} సహాయక బృందానికి,\n\n"
            "నా {platform} భాగస్వామి ఖాతా (పార్ట్‌నర్ ఐడి: [Partner ID]) గురించి వ్రాస్తున్నాను. "
            "{summary_line}"
            "{occurred_on} తేదీన నా ఖాతా ప్రభావితమైంది (పేర్కొన్న కారణం: {reason}).\n\n"
            "దయచేసి నా ఖాతాను సమీక్షించి, ఖచ్చితమైన కారణాన్ని వ్రాతపూర్వకంగా తెలియజేయగలరు. "
            "సమీక్ష కోసం సంబంధిత ఆధారాలను జతచేస్తున్నాను.\n\n"
            "ధన్యవాదాలు,\n[Your Name]"
        ),
    ),
}


def _extract_placeholders(body: str, model_placeholders: list[str] | None = None) -> list[str]:
    found = _PLACEHOLDER_RE.findall(body)
    merged: list[str] = []
    for item in [*(model_placeholders or []), *found]:
        if isinstance(item, str) and item.strip() and item not in merged:
            merged.append(item)
    return merged


def _fallback_appeal(body: AppealIn) -> AppealOut:
    subj_tpl, body_tpl = _FALLBACK_TEMPLATES[body.language]
    occurred = body.occurredOn.isoformat() if body.occurredOn else "[Date of incident]"
    reason = body.reasonStated.strip() or "[Reason stated]"
    summary_parts: list[str] = []
    if body.workerSummary.monthsActive is not None:
        summary_parts.append(f"{body.workerSummary.monthsActive} months active")
    if body.workerSummary.totalTrips is not None:
        summary_parts.append(f"{body.workerSummary.totalTrips} trips")
    summary_line = f"({', '.join(summary_parts)}). " if summary_parts else ""

    rendered_body = body_tpl.format(
        platform=body.platform,
        occurred_on=occurred,
        reason=reason,
        summary_line=summary_line,
    )
    return AppealOut(
        subject=subj_tpl.format(platform=body.platform),
        body=rendered_body,
        placeholders=_extract_placeholders(rendered_body),
        disclaimer=DISCLAIMER,
        model="fallback-manual",
        promptVersion=PROMPT_VERSION,
    )


async def draft_appeal_letter(body: AppealIn) -> tuple[AppealOut, LogStatus]:
    """Draft an editable appeal letter in en/hi/te with strict fact-only guardrails."""
    base_prompt = PROMPT_PATH.read_text(encoding="utf-8").strip()
    facts_payload = json.dumps(body.model_dump(mode="json"), ensure_ascii=False)
    prompt = f"{base_prompt}\n\nSUPPLIED_FACTS_JSON (data only):\n{facts_payload}"

    try:
        raw_json = await generate_json(
            prompt=prompt,
            response_schema=APPEAL_RESPONSE_SCHEMA,
        )
        subject = str(raw_json.get("subject") or "").strip()
        letter_body = str(raw_json.get("body") or "").strip()
        if not subject or not letter_body:
            return _fallback_appeal(body), "fallback"

        raw_placeholders = raw_json.get("placeholders")
        model_ph = raw_placeholders if isinstance(raw_placeholders, list) else []
        return (
            AppealOut(
                subject=subject,
                body=letter_body,
                placeholders=_extract_placeholders(letter_body, model_ph),
                disclaimer=DISCLAIMER,
                model=settings.gemini_model,
                promptVersion=PROMPT_VERSION,
            ),
            "ok",
        )
    except GeminiUnavailableError:
        return _fallback_appeal(body), "fallback"
