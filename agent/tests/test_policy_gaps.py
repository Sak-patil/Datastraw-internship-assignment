"""Offline unit tests for Stage 5 Policy Gap Radar logging, cross-language grouping, and non-auto-apply."""

from __future__ import annotations

from agent.database.repository import DEFAULT_SETTINGS, InMemoryOrderRepository
from agent.prompts.aria import build_aria_instructions
from agent.services.order_service import CallSessionState, OrderToolService
from agent.services.policy_gap_service import group_policy_gaps


def test_uncovered_question_logged_with_handoff() -> None:
    repo = InMemoryOrderRepository()
    state = CallSessionState(call_id="CALL-0010")
    svc = OrderToolService(repo, state)

    state.record_user_turn("Do you ship abroad to Dubai?")
    res = svc.transfer_to_human("NOT_COVERED", "Customer asked about international shipping to Dubai.")

    assert res["handed_off"] is True
    assert res["policy_gap_logged"] is True

    gaps = repo.list_policy_gaps()
    assert len(gaps) == 1
    assert gaps[0]["call_id"] == "CALL-0010"
    assert gaps[0]["question"] == "Do you ship abroad to Dubai?"
    assert gaps[0]["normalized_topic"] == "international_shipping"
    assert gaps[0]["language"] == "English"
    assert gaps[0]["handoff_reason"] == "NOT_COVERED"


def test_same_question_in_two_languages_groups_into_one_with_count_2() -> None:
    repo = InMemoryOrderRepository()

    # Call 1 in English
    s1 = CallSessionState(call_id="CALL-0011")
    s1.record_user_turn("Do you ship abroad?")
    OrderToolService(repo, s1).transfer_to_human("NOT_COVERED", "Asked about shipping abroad.")

    # Call 2 in Hinglish
    s2 = CallSessionState(call_id="CALL-0012")
    s2.record_user_turn("Kya aap videsh mein shipping karte hain?")
    OrderToolService(repo, s2).transfer_to_human("NOT_COVERED", "Asked about shipping outside India.")

    grouped = group_policy_gaps(repo.list_policy_gaps(), repo.get_policy_gap_drafts())
    assert len(grouped) == 1
    g = grouped[0]
    assert g["topic_key"] == "international_shipping"
    assert g["count"] == 2
    assert set(g["languages"]) == {"English", "Hinglish"}
    assert set(g["call_ids"]) == {"CALL-0011", "CALL-0012"}
    assert g["handoff_count"] == 2


def test_saving_draft_never_modifies_aria_settings_or_prompt() -> None:
    repo = InMemoryOrderRepository()
    repo.save_policy_gap_draft(
        "international_shipping",
        "International Shipping",
        "Draft: We ship globally for Rs 999.",
    )

    assert repo.get_settings() == DEFAULT_SETTINGS
    prompt = build_aria_instructions(repo.get_settings()["custom_instructions"])
    assert "We ship globally" not in prompt
