"""Offline unit tests for structured call record fields, enum validation, and fallbacks."""

from __future__ import annotations

from agent.database.repository import InMemoryOrderRepository
from agent.services.call_record_service import (
    build_structured_call_record,
    classify_call_with_gemini,
    validate_llm_classification,
)
from agent.services.order_service import CallSessionState, OrderToolService


def test_structured_record_exact_fields_and_python_ownership() -> None:
    repo = InMemoryOrderRepository()
    call_id = repo.allocate_call_id()
    assert call_id == "CALL-0001"
    settings = {"speed": 1.1, "tone": "Empathetic", "reply_length": "Short"}
    repo.create_call(call_id, "aria-room", settings)

    state = CallSessionState(call_id=call_id)
    svc = OrderToolService(repo, state)
    state.record_user_turn("Mera order ORD-103 cancel karna hai, digits 1177")
    state.record_transcript_line("user", "Mera order ORD-103 cancel karna hai, digits 1177")
    svc.get_order_details("ORD-103", "1177")
    svc.cancel_order("ORD-103")
    state.record_user_turn("Haan kar do")
    state.record_transcript_line("user", "Haan kar do")
    svc.cancel_order("ORD-103")

    llm_fields = classify_call_with_gemini(
        api_key="",
        model_name="gemini-3.5-flash-lite",
        state=state,
        configured_language="Auto",
    )
    record = build_structured_call_record(state, settings, llm_fields)
    repo.finalize_call(record)

    required_keys = {
        "call_id",
        "customer_intent",
        "order_id",
        "customer_verified",
        "resolution_status",
        "tools_used",
        "handed_off_to_human",
        "language",
        "customer_sentiment",
        "voice_settings",
        "call_summary",
    }
    assert required_keys.issubset(record.keys())
    assert record["call_id"] == "CALL-0001"
    assert record["order_id"] == "ORD-103"
    assert record["customer_verified"] is True
    assert record["resolution_status"] == "RESOLVED"
    assert record["tools_used"] == ["get_order_details", "cancel_order"]
    assert record["handed_off_to_human"] is False
    assert record["language"] == "Hinglish"
    assert record["voice_settings"] == settings


def test_validate_llm_classification_clamps_invalid_enums() -> None:
    fallback = {
        "customer_intent": "ORDER_STATUS",
        "customer_sentiment": "NEUTRAL",
        "language": "English",
        "call_summary": "Fallback summary.",
    }
    validated = validate_llm_classification(
        {
            "customer_intent": "HACK_DATABASE",
            "customer_sentiment": "FURIOUS",
            "language": "Klingon",
            "call_summary": "",
        },
        fallback,
    )
    assert validated == fallback
