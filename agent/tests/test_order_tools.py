"""Offline unit tests for Stage 2 validators, order guardrails, and handoff logic."""

from __future__ import annotations

from agent.database.repository import InMemoryOrderRepository
from agent.services.order_service import CallSessionState, OrderToolService
from agent.tools.validators import (
    is_clear_no_or_uncertain,
    is_clear_yes,
    normalize_order_id,
    normalize_phone_last4,
)


def _make_service() -> tuple[InMemoryOrderRepository, CallSessionState, OrderToolService]:
    repo = InMemoryOrderRepository()
    state = CallSessionState(call_id="CALL-TEST")
    return repo, state, OrderToolService(repo, state)


def test_spoken_order_id_and_phone_normalization() -> None:
    assert normalize_order_id("ORD-103") == "ORD-103"
    assert normalize_order_id("ord 103") == "ORD-103"
    assert normalize_order_id("O R D one zero three") == "ORD-103"
    assert normalize_order_id("one zero three") == "ORD-103"
    assert normalize_order_id("ek sau teen") == "ORD-103"
    assert normalize_order_id("एक सौ तीन") == "ORD-103"
    assert normalize_order_id("bad input") is None

    assert normalize_phone_last4("1177") == "1177"
    assert normalize_phone_last4("one one seven seven") == "1177"
    assert normalize_phone_last4("double one double seven") == "1177"
    assert normalize_phone_last4("ek ek saat saat") == "1177"
    assert normalize_phone_last4("12") is None


def test_wrong_digits_shares_nothing_and_does_not_leak_which_failed() -> None:
    _, state, svc = _make_service()
    res = svc.get_order_details("ORD-103", "9999")
    assert res["ok"] is False
    assert res["verified"] is False
    assert "order" not in res
    assert state.verified_order_id is None
    assert "did not match" in res["message"]
    assert "phone" in res["message"].lower() and "order id" in res["message"].lower()


def test_cancel_ord_103_requires_verification_and_two_turn_yes() -> None:
    repo, state, svc = _make_service()

    # Cannot cancel before verification
    unverified = svc.cancel_order("ORD-103")
    assert unverified["ok"] is False
    assert unverified["cancelled"] is False
    assert repo.get_order("ORD-103").status == "Processing"

    # Turn 1: Verify ORD-103 with 1177
    state.record_user_turn("Cancel my order ORD 103, last four digits 1177")
    lookup = svc.get_order_details("one zero three", "1177")
    assert lookup["ok"] is True
    assert lookup["order"]["status"] == "Processing"

    # First cancel call marks pending and asks confirmation
    first_cancel = svc.cancel_order("ORD-103")
    assert first_cancel["cancelled"] is False
    assert first_cancel["needs_confirmation"] is True
    assert repo.get_order("ORD-103").status == "Processing"

    # Same-turn LLM double-call must NOT auto-cancel
    same_turn = svc.cancel_order("ORD-103")
    assert same_turn["cancelled"] is False
    assert repo.get_order("ORD-103").status == "Processing"

    # Turn 2: Customer confirms with clear yes -> cancels in DB
    state.record_user_turn("Yes, please cancel it.")
    confirmed = svc.cancel_order("ORD-103")
    assert confirmed["ok"] is True
    assert confirmed["cancelled"] is True
    assert confirmed["status"] == "Cancelled"
    assert repo.get_order("ORD-103").status == "Cancelled"

    # Next lookup also sees Cancelled
    next_lookup = svc.get_order_details("ORD-103", "1177")
    assert next_lookup["order"]["status"] == "Cancelled"


def test_cancel_ord_103_aborted_on_no_or_maybe() -> None:
    for reply in ("no, keep it", "maybe later", "ruko nahi karna", "shayad"):
        repo, state, svc = _make_service()
        state.record_user_turn("Check ORD-103 digits 1177")
        svc.get_order_details("ORD-103", "1177")
        svc.cancel_order("ORD-103")

        state.record_user_turn(reply)
        aborted = svc.cancel_order("ORD-103")
        assert aborted["cancelled"] is False
        assert aborted["aborted"] is True
        assert repo.get_order("ORD-103").status == "Processing"


def test_cancel_ord_101_out_for_delivery_refused_with_door_refusal_note() -> None:
    repo, state, svc = _make_service()
    state.record_user_turn("Check ORD-101 digits 4321")
    lookup = svc.get_order_details("ORD-101", "4321")
    assert lookup["ok"] is True
    assert "refuse delivery at the door" in lookup["policy_notes"]

    res = svc.cancel_order("ORD-101")
    assert res["ok"] is False
    assert res["cancelled"] is False
    assert "Out for Delivery" in res["message"]
    assert "refuse delivery at the door" in res["message"]
    assert repo.get_order("ORD-101").status == "Out for Delivery"


def test_return_window_hints_for_ord_102_and_ord_104_and_ord_106() -> None:
    _, state, svc = _make_service()

    # ORD-102 delivered 14 days ago -> past 7-day return window
    r102 = svc.get_order_details("ORD-102", "8890")
    assert "past the 7-day return window" in r102["policy_notes"]

    # ORD-104 delivered 3 days ago -> unopened/unused only
    r104 = svc.get_order_details("ORD-104", "5602")
    assert "unopened, unused" in r104["policy_notes"]

    # ORD-106 delivered yesterday -> broken/damaged 48h with photos + transfer_to_human
    r106 = svc.get_order_details("ORD-106", "2468")
    assert "48 hours" in r106["policy_notes"]
    assert "photos" in r106["policy_notes"]

    handoff = svc.transfer_to_human(
        "DAMAGED_PRODUCT",
        "Rose Toner glass bottle arrived broken yesterday; within 48h replacement window; asked for photos.",
    )
    assert handoff["handed_off"] is True
    assert handoff["handoff"]["customer_name"] == "Imran Khan"
    assert handoff["handoff"]["order_id"] == "ORD-106"
    assert handoff["handoff"]["reason"] == "DAMAGED_PRODUCT"
    assert state.handed_off_to_human is True


def test_transfer_to_human_when_unverified() -> None:
    _, state, svc = _make_service()
    handoff = svc.transfer_to_human("NOT_COVERED", "Asked about international shipping.")
    assert handoff["handoff"]["customer_name"] == "Unverified"
    assert handoff["handoff"]["order_id"] == "Unverified"
    assert state.tools_used == ["transfer_to_human"]


def test_yes_and_no_classifier_edge_cases() -> None:
    assert is_clear_yes("haan kar do") is True
    assert is_clear_yes("Yes please") is True
    assert is_clear_yes("yes maybe") is False
    assert is_clear_yes("no, don't cancel") is False
    assert is_clear_no_or_uncertain("maybe") is True
    assert is_clear_no_or_uncertain("nahi") is True


def test_verification_locks_out_after_5_failed_attempts() -> None:
    _, state, svc = _make_service()
    for _ in range(5):
        res = svc.get_order_details("ORD-103", "9999")
        assert res["verified"] is False
    locked = svc.get_order_details("ORD-103", "1177")
    assert locked["verified"] is False
    assert "VERIFICATION_LOCKED" in locked["message"]
    assert state.failed_verifications == 5
