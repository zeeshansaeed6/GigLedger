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

_PLATFORM_DISPLAY: dict[str, str] = {
    "swiggy": "Swiggy",
    "zomato": "Zomato",
    "uber": "Uber",
    "ola": "Ola",
    "rapido": "Rapido",
    "zepto": "Zepto",
    "blinkit": "Blinkit",
}

APPEAL_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "subject": {"type": "STRING"},
        "body": {"type": "STRING"},
        "placeholders": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["subject", "body", "placeholders"],
}


def _extract_placeholders(body: str, model_placeholders: list[str] | None = None) -> list[str]:
    found = _PLACEHOLDER_RE.findall(body)
    merged: list[str] = []
    for item in [*(model_placeholders or []), *found]:
        if isinstance(item, str) and item.strip() and item not in merged:
            merged.append(item)
    return merged


def _format_summary(body: AppealIn) -> str:
    months = body.workerSummary.monthsActive
    trips = body.workerSummary.totalTrips
    parts: list[str] = []

    if body.language == "en":
        if months is not None and months > 0:
            unit = "month" if months == 1 else "months"
            parts.append(f"{months} {unit} active")
        if trips is not None and trips > 0:
            unit = "trip" if trips == 1 else "trips"
            parts.append(f"{trips} {unit}")
    elif body.language == "hi":
        if months is not None and months > 0:
            unit = "माह" if months == 1 else "महीने"
            parts.append(f"{months} {unit} सक्रिय")
        if trips is not None and trips > 0:
            parts.append(f"{trips} ट्रिप")
    else:  # te
        if months is not None and months > 0:
            unit = "నెల" if months == 1 else "నెలలు"
            parts.append(f"{months} {unit} యాక్టివ్")
        if trips is not None and trips > 0:
            parts.append(f"{trips} ట్రిప్పులు")

    return f"({', '.join(parts)}) " if parts else ""


def _build_facts_payload(body: AppealIn) -> dict[str, Any]:
    """Build sanitized facts dict for Gemini, omitting zero/empty summary counts."""
    data = body.model_dump(mode="json")
    summary = data.get("workerSummary") or {}
    data["workerSummary"] = {
        k: v
        for k, v in summary.items()
        if v is not None and (not isinstance(v, (int, float)) or v > 0)
    }
    return data


def _fallback_appeal(body: AppealIn) -> AppealOut:
    display = _PLATFORM_DISPLAY.get(body.platform)
    occurred = body.occurredOn.isoformat() if body.occurredOn else "[Date of incident]"
    reason = body.reasonStated.strip() or "[Reason stated]"
    summary_line = _format_summary(body)
    stmt = body.workerStatement.strip()

    lang: Language = body.language
    if lang == "en":
        team = f"{display} Support Team" if display else "Support Team"
        subject = (
            f"Request to review account status ({display})"
            if display
            else "Request to review account status"
        )
        acct = f"my {display} partner account" if display else "my partner account"
        expl = f"Explanation: {stmt}\n\n" if stmt else ""
        rendered_body = (
            f"Dear {team},\n\n"
            f"I am writing regarding {acct} (Partner ID: [Partner ID]). "
            f"{summary_line}"
            f"My account was affected on {occurred} (stated reason: {reason}).\n\n"
            f"{expl}"
            "Please review my account and share the specific reason in writing. "
            "I am attaching supporting records for your review.\n\n"
            "Thank you,\n[Your Name]"
        )
    elif lang == "hi":
        team = f"{display} सहायता टीम" if display else "सहायता टीम"
        subject = f"{display} खाते की समीक्षा के लिए अनुरोध" if display else "खाते की समीक्षा के लिए अनुरोध"
        acct = f"अपने {display} पार्टनर खाते" if display else "अपने पार्टनर खाते"
        expl = f"स्पष्टीकरण: {stmt}\n\n" if stmt else ""
        rendered_body = (
            f"प्रिय {team},\n\n"
            f"मैं {acct} (पार्टनर आईडी: [Partner ID]) के संबंध में लिख रहा/रही हूँ। "
            f"{summary_line}"
            f"दिनांक {occurred} को मेरा खाता प्रभावित हुआ (बताया गया कारण: {reason})।\n\n"
            f"{expl}"
            "कृपया मेरे खाते की समीक्षा करें और लिखित रूप में सटीक कारण साझा करें। "
            "मैं समीक्षा के लिए सहायक रिकॉर्ड संलग्न कर रहा/रही हूँ।\n\n"
            "धन्यवाद,\n[Your Name]"
        )
    else:  # te
        team = f"{display} సహాయక బృందానికి" if display else "సహాయక బృందానికి"
        subject = f"{display} ఖాతా సమీక్ష కోసం అభ్యర్థన" if display else "ఖాతా సమీక్ష కోసం అభ్యర్థన"
        acct = f"నా {display} భాగస్వామి ఖాతా" if display else "నా భాగస్వామి ఖాతా"
        expl = f"వివరణ: {stmt}\n\n" if stmt else ""
        rendered_body = (
            f"ప్రియమైన {team},\n\n"
            f"{acct} (పార్ట్‌నర్ ఐడి: [Partner ID]) గురించి వ్రాస్తున్నాను. "
            f"{summary_line}"
            f"{occurred} తేదీన నా ఖాతా ప్రభావితమైంది (పేర్కొన్న కారణం: {reason}).\n\n"
            f"{expl}"
            "దయచేసి నా ఖాతాను సమీక్షించి, ఖచ్చితమైన కారణాన్ని వ్రాతపూర్వకంగా తెలియజేయగలరు. "
            "సమీక్ష కోసం సంబంధిత ఆధారాలను జతచేస్తున్నాను.\n\n"
            "ధన్యవాదాలు,\n[Your Name]"
        )

    return AppealOut(
        subject=subject,
        body=rendered_body,
        placeholders=_extract_placeholders(rendered_body),
        disclaimer=DISCLAIMER,
        model="fallback-manual",
        promptVersion=PROMPT_VERSION,
    )


async def draft_appeal_letter(body: AppealIn) -> tuple[AppealOut, LogStatus]:
    """Draft an editable appeal letter in en/hi/te with strict fact-only guardrails."""
    base_prompt = PROMPT_PATH.read_text(encoding="utf-8").strip()
    facts_payload = json.dumps(_build_facts_payload(body), ensure_ascii=False)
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
