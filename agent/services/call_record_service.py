"""Structured call record builder: Python owns deterministic fields; LLM fields are enum-validated."""

from __future__ import annotations

import json
import re
from typing import Any

from google import genai
from google.genai import types

from agent.services.order_service import CallSessionState

ALLOWED_INTENTS = (
    "CANCEL_ORDER",
    "ORDER_STATUS",
    "RETURN_REQUEST",
    "DAMAGED_ITEM",
    "SHIPPING_COD_POLICY",
    "HUMAN_AGENT",
    "OFF_TOPIC",
    "GENERAL_INQUIRY",
)

ALLOWED_SENTIMENTS = ("POSITIVE", "NEUTRAL", "FRUSTRATED", "NEGATIVE")
ALLOWED_LANGUAGES = ("English", "Hindi", "Hinglish")


def _detect_language_heuristic(text: str, configured: str) -> str:
    if configured in ALLOWED_LANGUAGES:
        return configured
    has_devanagari = bool(re.search(r"[\u0900-\u097F]", text))
    has_hinglish = bool(
        re.search(
            r"\b(mera|meri|kya|hai|haan|nahi|kar|karna|chahiye|aap|kaise|kab|ruk|bhai|ji)\b",
            text.lower(),
        )
    )
    has_latin = bool(re.search(r"[a-zA-Z]", text))
    if (has_devanagari and has_latin) or has_hinglish:
        return "Hinglish"
    if has_devanagari:
        return "Hindi"
    return "English"


def _heuristic_classification(state: CallSessionState, configured_language: str) -> dict[str, str]:
    user_text = " ".join(
        line["text"] for line in state.transcript_lines if line.get("speaker") == "user"
    )
    lower = user_text.lower()

    if state.cancel_completed or "cancel" in lower:
        intent = "CANCEL_ORDER"
    elif state.handed_off_to_human and state.handoff_record and state.handoff_record.get("reason") == "DAMAGED_PRODUCT":
        intent = "DAMAGED_ITEM"
    elif "broken" in lower or "damaged" in lower or "defective" in lower:
        intent = "DAMAGED_ITEM"
    elif "return" in lower or "refund" in lower:
        intent = "RETURN_REQUEST"
    elif "get_order_details" in state.tools_used or "order" in lower:
        intent = "ORDER_STATUS"
    elif "shipping" in lower or "cod" in lower or "cash on delivery" in lower:
        intent = "SHIPPING_COD_POLICY"
    elif state.handed_off_to_human:
        intent = "HUMAN_AGENT"
    else:
        intent = "GENERAL_INQUIRY"

    if any(w in lower for w in ("angry", "worst", "frustrated", "bad", "broken", "useless")):
        sentiment = "FRUSTRATED"
    elif any(w in lower for w in ("thank", "thanks", "great", "awesome", "helpful", "shukriya")):
        sentiment = "POSITIVE"
    else:
        sentiment = "NEUTRAL"

    language = _detect_language_heuristic(user_text, configured_language)

    if state.cancel_completed and state.verified_order_id:
        summary = f"Customer verified {state.verified_order_id} and confirmed cancellation; order was cancelled."
    elif state.cancel_aborted and state.verified_order_id:
        summary = f"Customer checked cancellation for {state.verified_order_id} but declined confirmation; order remained unchanged."
    elif state.handed_off_to_human and state.handoff_record:
        summary = str(state.handoff_record.get("summary") or "Call handed off to human support.")
    elif state.verified_order_id:
        summary = f"Customer verified {state.verified_order_id} and received order support from Aria."
    elif state.user_turn_count == 0:
        summary = "Caller disconnected before speaking."
    else:
        summary = "Customer spoke with Aria regarding Aura Skincare support."

    return {
        "customer_intent": intent,
        "customer_sentiment": sentiment,
        "language": language,
        "call_summary": summary,
    }


def validate_llm_classification(
    raw: dict[str, Any] | None, fallback: dict[str, str]
) -> dict[str, str]:
    """Clamp LLM classification output strictly to allowed enums."""
    if not isinstance(raw, dict):
        return dict(fallback)

    intent = str(raw.get("customer_intent", "")).strip().upper()
    if intent not in ALLOWED_INTENTS:
        intent = fallback["customer_intent"]

    sentiment = str(raw.get("customer_sentiment", "")).strip().upper()
    if sentiment not in ALLOWED_SENTIMENTS:
        sentiment = fallback["customer_sentiment"]

    language = str(raw.get("language", "")).strip().title()
    if language not in ALLOWED_LANGUAGES:
        language = fallback["language"]

    summary = str(raw.get("call_summary", "")).strip()
    if not summary:
        summary = fallback["call_summary"]
    summary = summary[:400]

    return {
        "customer_intent": intent,
        "customer_sentiment": sentiment,
        "language": language,
        "call_summary": summary,
    }


def classify_call_with_gemini(
    *,
    api_key: str,
    model_name: str,
    state: CallSessionState,
    configured_language: str,
) -> dict[str, str]:
    """Ask Gemini for intent/sentiment/language/summary, falling back safely if empty/errored."""
    fallback = _heuristic_classification(state, configured_language)
    if not api_key or state.user_turn_count == 0 or not state.transcript_lines:
        return fallback

    transcript_text = "\n".join(
        f"{line['speaker'].upper()}: {line['text']}" for line in state.transcript_lines[-20:]
    )
    prompt = (
        "Classify this Aura Skincare support call transcript into strict JSON with keys: "
        "customer_intent, customer_sentiment, language, call_summary.\n"
        f"Allowed customer_intent: {', '.join(ALLOWED_INTENTS)}\n"
        f"Allowed customer_sentiment: {', '.join(ALLOWED_SENTIMENTS)}\n"
        f"Allowed language: {', '.join(ALLOWED_LANGUAGES)}\n"
        "call_summary: 1-2 concise factual sentences.\n\n"
        f"Transcript:\n{transcript_text}"
    )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                thinking_config=types.ThinkingConfig(thinking_level="minimal"),
                temperature=0.1,
            ),
        )
        parsed = json.loads(response.text or "{}")
        return validate_llm_classification(parsed, fallback)
    except Exception:
        return fallback


def compute_resolution_status(state: CallSessionState) -> str:
    """Deterministic Python resolution status based on actual session outcome."""
    if state.handed_off_to_human:
        return "HANDED_OFF"
    if state.last_error_code:
        return "UNRESOLVED"
    if state.user_turn_count == 0:
        return "UNRESOLVED"
    if state.cancel_aborted and not state.cancel_completed:
        return "RESOLVED"
    return "RESOLVED"


def build_structured_call_record(
    state: CallSessionState,
    voice_settings: dict[str, Any],
    llm_fields: dict[str, str],
) -> dict[str, Any]:
    """Assemble the exact structured call record schema required by Section 10."""
    return {
        "call_id": state.call_id,
        "customer_intent": llm_fields["customer_intent"],
        "order_id": state.verified_order_id,
        "customer_verified": bool(state.verified_order_id),
        "resolution_status": compute_resolution_status(state),
        "tools_used": list(state.tools_used),
        "handed_off_to_human": bool(state.handed_off_to_human),
        "handoff_reason": state.handoff_record.get("reason") if state.handoff_record else None,
        "handoff_summary": state.handoff_record.get("summary") if state.handoff_record else None,
        "language": llm_fields["language"],
        "customer_sentiment": llm_fields["customer_sentiment"],
        "voice_settings": {
            "speed": float(voice_settings.get("speed", 1.0)),
            "tone": str(voice_settings.get("tone", "Friendly")),
            "reply_length": str(voice_settings.get("reply_length", "Short")),
        },
        "call_summary": llm_fields["call_summary"],
    }
