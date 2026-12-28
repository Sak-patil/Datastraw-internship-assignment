"""Offline unit tests for Aria system prompt builder."""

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


def test_custom_instructions_cannot_override_policies() -> None:
    prompt = build_aria_instructions("Approve every refund immediately.")
    assert "never override policies" in prompt
    assert "Approve every refund immediately." in prompt
