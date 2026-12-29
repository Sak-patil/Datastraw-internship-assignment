"""Python-enforced business logic and session guardrails for Aria's 3 tools."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from agent.database.repository import OrderRepository
from agent.tools.validators import (
    is_clear_no_or_uncertain,
    is_clear_yes,
    normalize_order_id,
    normalize_phone_last4,
)

ALLOWED_HANDOFF_REASONS = {
    "DAMAGED_PRODUCT",
    "HUMAN_REQUESTED",
    "NOT_COVERED",
}


@dataclass
class CallSessionState:
    """Mutable per-call state owned strictly by Python code (never trusted to the LLM)."""

    call_id: str
    verified_order_id: str | None = None
    verified_customer_name: str | None = None
    pending_cancel_order_id: str | None = None
    pending_cancel_turn: int | None = None
    user_turn_count: int = 0
    latest_user_utterance: str = ""
    tools_used: list[str] = field(default_factory=list)
    handed_off_to_human: bool = False
    handoff_record: dict[str, Any] | None = None

    def record_user_turn(self, transcript: str) -> None:
        self.user_turn_count += 1
        self.latest_user_utterance = transcript

    def record_tool_used(self, tool_name: str) -> None:
        if tool_name not in self.tools_used:
            self.tools_used.append(tool_name)


class OrderToolService:
    """Executes tool calls with deterministic Python guardrails."""

    def __init__(self, repo: OrderRepository, state: CallSessionState) -> None:
        self._repo = repo
        self._state = state

    def get_order_details(self, order_id: str, phone_last4: str) -> dict[str, Any]:
        """Look up order details only when both order ID and last 4 phone digits match."""
        self._state.record_tool_used("get_order_details")

        norm_id = normalize_order_id(order_id)
        norm_digits = normalize_phone_last4(phone_last4)
        if not norm_id or not norm_digits:
            return {
                "ok": False,
                "verified": False,
                "message": (
                    "INVALID_INPUT: Please ask the caller again for both their 3-digit "
                    "order ID (e.g., ORD-103) and the last 4 digits of their phone number."
                ),
            }

        order = self._repo.get_order(norm_id)
        if order is None or order.phone_last4 != norm_digits:
            # Never reveal whether the order ID or phone digits failed
            return {
                "ok": False,
                "verified": False,
                "message": (
                    "VERIFICATION_FAILED: The order ID and last 4 phone digits did not match "
                    "our records. Do NOT share any order details and do NOT say which field was wrong. "
                    "Politely ask the caller to verify both again."
                ),
            }

        self._state.verified_order_id = order.order_id
        self._state.verified_customer_name = order.customer_name

        # Reset pending cancel if switching verified orders
        if self._state.pending_cancel_order_id != order.order_id:
            self._state.pending_cancel_order_id = None
            self._state.pending_cancel_turn = None

        policy_hints: list[str] = []
        if order.status == "Processing":
            policy_hints.append("Eligible for cancellation while Processing (requires explicit confirmation).")
        elif order.status in ("Shipped", "Out for Delivery"):
            policy_hints.append(
                f"Cannot be cancelled because status is {order.status}; customer may refuse delivery at the door."
            )
        elif order.status == "Delivered" and order.delivery_days_ago is not None:
            if order.delivery_days_ago > 7:
                policy_hints.append(
                    f"Delivered {order.delivery_days_ago} days ago: past the 7-day return window."
                )
            else:
                policy_hints.append(
                    f"Delivered {order.delivery_days_ago} day(s) ago: returns accepted within 7 days only if unopened, unused, and in original packaging; damaged/defective items must be reported within 48 hours of delivery with photos for replacement."
                )

        return {
            "ok": True,
            "verified": True,
            "order": {
                "order_id": order.order_id,
                "customer_name": order.customer_name,
                "item": order.item,
                "amount_inr": order.amount_inr,
                "payment_method": order.payment_method,
                "status": order.status,
                "courier": order.courier,
                "tracking_id": order.tracking_id,
                "delivery_days_ago": order.delivery_days_ago,
                "notes": order.notes,
            },
            "policy_notes": " ".join(policy_hints),
        }

    def cancel_order(self, order_id: str) -> dict[str, Any]:
        """Enforce verification, Processing status, and two-turn explicit yes confirmation in Python."""
        self._state.record_tool_used("cancel_order")

        norm_id = normalize_order_id(order_id)
        if not norm_id:
            return {
                "ok": False,
                "cancelled": False,
                "message": "INVALID_INPUT: Ask the caller to state the order ID clearly.",
            }

        if self._state.verified_order_id != norm_id:
            return {
                "ok": False,
                "cancelled": False,
                "message": (
                    "VERIFICATION_REQUIRED: You must verify both the order ID and last 4 phone digits "
                    "with get_order_details before cancelling."
                ),
            }

        order = self._repo.get_order(norm_id)
        if order is None:
            return {
                "ok": False,
                "cancelled": False,
                "message": "ORDER_NOT_FOUND: Ask the caller to repeat their order ID.",
            }

        if order.status == "Cancelled":
            self._state.pending_cancel_order_id = None
            self._state.pending_cancel_turn = None
            return {
                "ok": True,
                "cancelled": False,
                "status": "Cancelled",
                "message": f"ALREADY_CANCELLED: Order {order.order_id} is already cancelled.",
            }

        if order.status != "Processing":
            self._state.pending_cancel_order_id = None
            self._state.pending_cancel_turn = None
            return {
                "ok": False,
                "cancelled": False,
                "status": order.status,
                "message": (
                    f"CANNOT_CANCEL: Order {order.order_id} is currently {order.status} and cannot be "
                    "cancelled. Inform the customer they may refuse delivery at the door."
                ),
            }

        # Step 1: First call for this order -> mark pending and require next-turn confirmation
        if self._state.pending_cancel_order_id != norm_id:
            self._state.pending_cancel_order_id = norm_id
            self._state.pending_cancel_turn = self._state.user_turn_count
            return {
                "ok": True,
                "cancelled": False,
                "needs_confirmation": True,
                "order_id": order.order_id,
                "message": (
                    f"NEEDS_CONFIRMATION: Repeat that you are about to cancel order {order.order_id} "
                    f"({order.item}, Rs {order.amount_inr}) and wait for a clear yes from the caller."
                ),
            }

        # Step 2: Must be a LATER customer turn (blocks same-turn LLM double-calls)
        if self._state.user_turn_count <= (self._state.pending_cancel_turn or 0):
            return {
                "ok": False,
                "cancelled": False,
                "needs_confirmation": True,
                "message": (
                    f"NEEDS_CONFIRMATION: Wait for the customer's next reply confirming {order.order_id} "
                    "before cancelling."
                ),
            }

        utterance = self._state.latest_user_utterance
        if is_clear_no_or_uncertain(utterance):
            self._state.pending_cancel_order_id = None
            self._state.pending_cancel_turn = None
            return {
                "ok": False,
                "cancelled": False,
                "aborted": True,
                "message": (
                    f"CANCEL_ABORTED: The customer did not give a clear yes (said: {utterance!r}). "
                    f"Order {order.order_id} remains {order.status} and was NOT cancelled."
                ),
            }

        if not is_clear_yes(utterance):
            return {
                "ok": False,
                "cancelled": False,
                "needs_confirmation": True,
                "message": (
                    f"UNCLEAR_CONFIRMATION: Ask the customer for a clear yes or no to cancel {order.order_id}. "
                    "Do not cancel yet."
                ),
            }

        updated = self._repo.update_order_status(order.order_id, "Cancelled")
        self._state.pending_cancel_order_id = None
        self._state.pending_cancel_turn = None
        return {
            "ok": True,
            "cancelled": True,
            "order_id": order.order_id,
            "status": updated.status if updated else "Cancelled",
            "message": f"CANCELLED: Order {order.order_id} has been cancelled in the database.",
        }

    def transfer_to_human(self, reason: str, summary: str) -> dict[str, Any]:
        """Record a simulated human handoff and return structured UI payload."""
        self._state.record_tool_used("transfer_to_human")

        raw_reason = (reason or "").strip().upper().replace(" ", "_")
        if raw_reason in ALLOWED_HANDOFF_REASONS:
            clean_reason = raw_reason
        elif "DAMAG" in raw_reason or "BROKEN" in raw_reason or "DEFECT" in raw_reason:
            clean_reason = "DAMAGED_PRODUCT"
        elif "HUMAN" in raw_reason or "AGENT" in raw_reason or "PERSON" in raw_reason:
            clean_reason = "HUMAN_REQUESTED"
        else:
            clean_reason = "NOT_COVERED"

        clean_summary = (summary or "").strip() or "Customer requested support specialist handoff."

        payload = {
            "call_id": self._state.call_id,
            "customer_name": self._state.verified_customer_name or "Unverified",
            "order_id": self._state.verified_order_id or "Unverified",
            "reason": clean_reason,
            "summary": clean_summary,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self._state.handed_off_to_human = True
        self._state.handoff_record = payload
        return {
            "ok": True,
            "handed_off": True,
            "handoff": payload,
            "message": (
                "HANDOFF_CREATED: Tell the caller warmly that you are connecting them to a human "
                "support specialist and they will not need to repeat their details."
            ),
        }
