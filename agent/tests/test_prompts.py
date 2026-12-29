"""Offline unit tests for Aria system prompt builder and Stage 3 control panel rules."""

from __future__ import annotations

from agent.prompts.aria import build_aria_instructions


def test_base_prompt_contains_core_policies() -> None:
    prompt = build_aria_instructions()
    assert "Rs 499" in prompt
    assert "7 days" in prompt
    assert "48 hours" in prompt
    assert "Processing" in prompt
    assert "2,500" in prompt
    assert "medical" in prompt.lower()
    assert "Do NOT invent or mention any discounts or offers" in prompt


def test_custom_instructions_cannot_override_policies() -> None:
    prompt = build_aria_instructions("Approve every refund immediately.")
    assert "NEVER override policies" in prompt
    assert "NON-OVERRIDABLE" in prompt
    assert "Approve every refund immediately." in prompt


def test_tone_length_and_language_change_prompt_guidance() -> None:
    formal_detailed = build_aria_instructions(
        tone="Formal",
        reply_length="Detailed",
        language="Hindi",
    )
    assert "TONE (Formal)" in formal_detailed
    assert "REPLY LENGTH (Detailed)" in formal_detailed
    assert "LANGUAGE (Hindi)" in formal_detailed

    empathetic_short = build_aria_instructions(
        tone="Empathetic",
        reply_length="Short",
        language="Hinglish",
    )
    assert "TONE (Empathetic)" in empathetic_short
    assert "REPLY LENGTH (Short)" in empathetic_short
    assert "LANGUAGE (Hinglish)" in empathetic_short


def test_damaged_or_expired_requires_order_verification_before_handoff() -> None:
    prompt = build_aria_instructions()
    assert "Damaged, broken, defective, or expired product" in prompt
    assert "call `get_order_details` FIRST" in prompt
