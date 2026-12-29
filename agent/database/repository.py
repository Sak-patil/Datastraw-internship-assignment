"""Database repositories (Neon PostgreSQL + offline InMemory for unit tests)."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol

import psycopg

from agent.database.seed import SEED_ORDERS, OrderRecord

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

DEFAULT_SETTINGS: dict[str, Any] = {
    "speed": 1.0,
    "tone": "Friendly",
    "voice": "priya",
    "language": "Auto",
    "reply_length": "Short",
    "custom_instructions": "",
}


class OrderRepository(Protocol):
    def get_order(self, order_id: str) -> OrderRecord | None: ...
    def list_orders(self) -> list[OrderRecord]: ...
    def update_order_status(self, order_id: str, new_status: str) -> OrderRecord | None: ...
    def reset_demo_orders(self) -> list[OrderRecord]: ...
    def get_settings(self) -> dict[str, Any]: ...
    def allocate_call_id(self) -> str: ...
    def create_call(self, call_id: str, room_name: str, voice_settings: dict[str, Any]) -> None: ...
    def append_transcript(self, call_id: str, speaker: str, text: str, response_ms: int | None) -> None: ...
    def append_tool_log(self, call_id: str, tool_name: str, arguments: dict[str, Any], result: str, success: bool) -> None: ...
    def finalize_call(self, record: dict[str, Any]) -> None: ...
    def list_calls(self, limit: int = 50) -> list[dict[str, Any]]: ...
    def get_call_detail(self, call_id: str) -> dict[str, Any] | None: ...
    def append_policy_gap(
        self,
        *,
        call_id: str,
        question: str,
        normalized_topic: str,
        language: str,
        handoff_reason: str,
    ) -> None: ...
    def list_policy_gaps(self) -> list[dict[str, Any]]: ...
    def get_policy_gap_drafts(self) -> dict[str, str]: ...
    def save_policy_gap_draft(self, topic_key: str, title: str, draft_text: str) -> None: ...


class InMemoryOrderRepository:
    """Deterministic in-memory repository for fast offline tests."""

    def __init__(self) -> None:
        self._orders: dict[str, OrderRecord] = {o.order_id: o for o in SEED_ORDERS}
        self._call_counter = 0
        self._calls: dict[str, dict[str, Any]] = {}
        self._transcripts: dict[str, list[dict[str, Any]]] = {}
        self._tool_logs: dict[str, list[dict[str, Any]]] = {}
        self._policy_gaps: list[dict[str, Any]] = []
        self._policy_gap_drafts: dict[str, str] = {}

    def get_order(self, order_id: str) -> OrderRecord | None:
        return self._orders.get(order_id)

    def list_orders(self) -> list[OrderRecord]:
        return sorted(self._orders.values(), key=lambda o: o.order_id)

    def update_order_status(self, order_id: str, new_status: str) -> OrderRecord | None:
        existing = self._orders.get(order_id)
        if existing is None:
            return None
        updated = replace(existing, status=new_status)
        self._orders[order_id] = updated
        return updated

    def reset_demo_orders(self) -> list[OrderRecord]:
        self._orders = {o.order_id: o for o in SEED_ORDERS}
        return self.list_orders()

    def get_settings(self) -> dict[str, Any]:
        return dict(DEFAULT_SETTINGS)

    def allocate_call_id(self) -> str:
        self._call_counter += 1
        return f"CALL-{self._call_counter:04d}"

    def create_call(self, call_id: str, room_name: str, voice_settings: dict[str, Any]) -> None:
        self._calls[call_id] = {
            "call_id": call_id,
            "room_name": room_name,
            "voice_settings": voice_settings,
            "resolution_status": "IN_PROGRESS",
        }
        self._transcripts.setdefault(call_id, [])
        self._tool_logs.setdefault(call_id, [])

    def append_transcript(self, call_id: str, speaker: str, text: str, response_ms: int | None) -> None:
        self._transcripts.setdefault(call_id, []).append(
            {"speaker": speaker, "text": text, "response_ms": response_ms}
        )

    def append_tool_log(
        self, call_id: str, tool_name: str, arguments: dict[str, Any], result: str, success: bool
    ) -> None:
        self._tool_logs.setdefault(call_id, []).append(
            {"tool_name": tool_name, "arguments": arguments, "result": result, "success": success}
        )

    def finalize_call(self, record: dict[str, Any]) -> None:
        cid = record["call_id"]
        existing = self._calls.get(cid, {})
        self._calls[cid] = {**existing, **record}

    def list_calls(self, limit: int = 50) -> list[dict[str, Any]]:
        return list(reversed(list(self._calls.values())))[:limit]

    def get_call_detail(self, call_id: str) -> dict[str, Any] | None:
        call = self._calls.get(call_id)
        if not call:
            return None
        return {
            "call": call,
            "transcripts": self._transcripts.get(call_id, []),
            "tool_logs": self._tool_logs.get(call_id, []),
        }

    def append_policy_gap(
        self,
        *,
        call_id: str,
        question: str,
        normalized_topic: str,
        language: str,
        handoff_reason: str,
    ) -> None:
        self._policy_gaps.append(
            {
                "id": len(self._policy_gaps) + 1,
                "call_id": call_id,
                "question": question,
                "normalized_topic": normalized_topic,
                "language": language,
                "handoff_reason": handoff_reason,
                "created_at": "2026-12-29T00:00:00+00:00",
            }
        )

    def list_policy_gaps(self) -> list[dict[str, Any]]:
        return list(self._policy_gaps)

    def get_policy_gap_drafts(self) -> dict[str, str]:
        return dict(self._policy_gap_drafts)

    def save_policy_gap_draft(self, topic_key: str, title: str, draft_text: str) -> None:
        self._policy_gap_drafts[topic_key] = draft_text


class PostgresOrderRepository:
    """Neon PostgreSQL repository using psycopg 3."""

    def __init__(self, database_url: str) -> None:
        if not database_url:
            raise ValueError("DATABASE_URL is required for PostgresOrderRepository")
        self._database_url = database_url

    def _connect(self) -> psycopg.Connection:
        return psycopg.connect(self._database_url)

    def ensure_schema_and_seed(self) -> None:
        """Create tables if missing and insert the 6 demo orders if orders table is empty."""
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(schema_sql)
                cur.execute("SELECT COUNT(*) FROM orders")
                count = cur.fetchone()[0]
                if count == 0:
                    self._insert_seed_rows(cur)
                cur.execute("INSERT INTO settings (id) VALUES (1) ON CONFLICT (id) DO NOTHING")
            conn.commit()

    def _insert_seed_rows(self, cur: psycopg.Cursor) -> None:
        for o in SEED_ORDERS:
            cur.execute(
                """
                INSERT INTO orders (
                    order_id, customer_name, phone_last4, item, amount_inr,
                    payment_method, status, courier, tracking_id, delivery_days_ago, notes
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (order_id) DO UPDATE SET
                    customer_name = EXCLUDED.customer_name,
                    phone_last4 = EXCLUDED.phone_last4,
                    item = EXCLUDED.item,
                    amount_inr = EXCLUDED.amount_inr,
                    payment_method = EXCLUDED.payment_method,
                    status = EXCLUDED.status,
                    courier = EXCLUDED.courier,
                    tracking_id = EXCLUDED.tracking_id,
                    delivery_days_ago = EXCLUDED.delivery_days_ago,
                    notes = EXCLUDED.notes,
                    updated_at = NOW()
                """,
                (
                    o.order_id,
                    o.customer_name,
                    o.phone_last4,
                    o.item,
                    o.amount_inr,
                    o.payment_method,
                    o.status,
                    o.courier,
                    o.tracking_id,
                    o.delivery_days_ago,
                    o.notes,
                ),
            )

    @staticmethod
    def _row_to_record(row: tuple) -> OrderRecord:
        return OrderRecord(
            order_id=row[0],
            customer_name=row[1],
            phone_last4=row[2],
            item=row[3],
            amount_inr=row[4],
            payment_method=row[5],
            status=row[6],
            courier=row[7],
            tracking_id=row[8],
            delivery_days_ago=row[9],
            notes=row[10],
        )

    def get_order(self, order_id: str) -> OrderRecord | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT order_id, customer_name, phone_last4, item, amount_inr,
                           payment_method, status, courier, tracking_id, delivery_days_ago, notes
                    FROM orders WHERE order_id = %s
                    """,
                    (order_id,),
                )
                row = cur.fetchone()
        return self._row_to_record(row) if row else None

    def list_orders(self) -> list[OrderRecord]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT order_id, customer_name, phone_last4, item, amount_inr,
                           payment_method, status, courier, tracking_id, delivery_days_ago, notes
                    FROM orders ORDER BY order_id
                    """
                )
                rows = cur.fetchall()
        return [self._row_to_record(r) for r in rows]

    def update_order_status(self, order_id: str, new_status: str) -> OrderRecord | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE orders
                    SET status = %s, updated_at = NOW()
                    WHERE order_id = %s
                    RETURNING order_id, customer_name, phone_last4, item, amount_inr,
                              payment_method, status, courier, tracking_id, delivery_days_ago, notes
                    """,
                    (new_status, order_id),
                )
                row = cur.fetchone()
            conn.commit()
        return self._row_to_record(row) if row else None

    def reset_demo_orders(self) -> list[OrderRecord]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM orders")
                self._insert_seed_rows(cur)
            conn.commit()
        return self.list_orders()

    def get_settings(self) -> dict[str, Any]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT speed, tone, voice, language, reply_length, custom_instructions
                    FROM settings WHERE id = 1
                    """
                )
                row = cur.fetchone()
        if not row:
            return dict(DEFAULT_SETTINGS)
        return {
            "speed": float(row[0]),
            "tone": str(row[1]),
            "voice": str(row[2]),
            "language": str(row[3]),
            "reply_length": str(row[4]),
            "custom_instructions": str(row[5] or ""),
        }

    def allocate_call_id(self) -> str:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT nextval('call_seq')")
                seq = int(cur.fetchone()[0])
            conn.commit()
        return f"CALL-{seq:04d}"

    def create_call(self, call_id: str, room_name: str, voice_settings: dict[str, Any]) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO calls (call_id, room_name, voice_settings, resolution_status)
                    VALUES (%s, %s, %s::jsonb, 'IN_PROGRESS')
                    ON CONFLICT (call_id) DO NOTHING
                    """,
                    (call_id, room_name, json.dumps(voice_settings)),
                )
            conn.commit()

    def append_transcript(self, call_id: str, speaker: str, text: str, response_ms: int | None) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO transcripts (call_id, speaker, text, response_ms)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (call_id, speaker, text, response_ms),
                )
            conn.commit()

    def append_tool_log(
        self, call_id: str, tool_name: str, arguments: dict[str, Any], result: str, success: bool
    ) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tool_logs (call_id, tool_name, arguments, result, success)
                    VALUES (%s, %s, %s::jsonb, %s, %s)
                    """,
                    (call_id, tool_name, json.dumps(arguments), result, success),
                )
            conn.commit()

    def finalize_call(self, record: dict[str, Any]) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE calls
                    SET customer_intent = %s,
                        order_id = %s,
                        customer_verified = %s,
                        resolution_status = %s,
                        tools_used = %s::jsonb,
                        handed_off_to_human = %s,
                        handoff_reason = %s,
                        handoff_summary = %s,
                        language = %s,
                        customer_sentiment = %s,
                        voice_settings = %s::jsonb,
                        call_summary = %s,
                        ended_at = NOW()
                    WHERE call_id = %s
                    """,
                    (
                        record["customer_intent"],
                        record.get("order_id"),
                        bool(record.get("customer_verified")),
                        record["resolution_status"],
                        json.dumps(record.get("tools_used", [])),
                        bool(record.get("handed_off_to_human")),
                        record.get("handoff_reason"),
                        record.get("handoff_summary"),
                        record["language"],
                        record["customer_sentiment"],
                        json.dumps(record.get("voice_settings", {})),
                        record["call_summary"],
                        record["call_id"],
                    ),
                )
            conn.commit()

    def list_calls(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT call_id, customer_intent, order_id, customer_verified,
                           resolution_status, tools_used, handed_off_to_human,
                           language, customer_sentiment, voice_settings, call_summary,
                           started_at, ended_at
                    FROM calls
                    ORDER BY started_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                rows = cur.fetchall()
        return [
            {
                "call_id": r[0],
                "customer_intent": r[1],
                "order_id": r[2],
                "customer_verified": r[3],
                "resolution_status": r[4],
                "tools_used": r[5],
                "handed_off_to_human": r[6],
                "language": r[7],
                "customer_sentiment": r[8],
                "voice_settings": r[9],
                "call_summary": r[10],
                "started_at": r[11].isoformat() if r[11] else None,
                "ended_at": r[12].isoformat() if r[12] else None,
            }
            for r in rows
        ]

    def get_call_detail(self, call_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT call_id, customer_intent, order_id, customer_verified,
                           resolution_status, tools_used, handed_off_to_human,
                           language, customer_sentiment, voice_settings, call_summary,
                           started_at, ended_at, handoff_reason, handoff_summary
                    FROM calls WHERE call_id = %s
                    """,
                    (call_id,),
                )
                c = cur.fetchone()
                if not c:
                    return None
                cur.execute(
                    """
                    SELECT speaker, text, response_ms, created_at
                    FROM transcripts WHERE call_id = %s ORDER BY id ASC
                    """,
                    (call_id,),
                )
                t_rows = cur.fetchall()
                cur.execute(
                    """
                    SELECT tool_name, arguments, result, success, created_at
                    FROM tool_logs WHERE call_id = %s ORDER BY id ASC
                    """,
                    (call_id,),
                )
                l_rows = cur.fetchall()

        return {
            "call": {
                "call_id": c[0],
                "customer_intent": c[1],
                "order_id": c[2],
                "customer_verified": c[3],
                "resolution_status": c[4],
                "tools_used": c[5],
                "handed_off_to_human": c[6],
                "language": c[7],
                "customer_sentiment": c[8],
                "voice_settings": c[9],
                "call_summary": c[10],
                "started_at": c[11].isoformat() if c[11] else None,
                "ended_at": c[12].isoformat() if c[12] else None,
                "handoff_reason": c[13],
                "handoff_summary": c[14],
            },
            "transcripts": [
                {
                    "speaker": r[0],
                    "text": r[1],
                    "response_ms": r[2],
                    "created_at": r[3].isoformat() if r[3] else None,
                }
                for r in t_rows
            ],
            "tool_logs": [
                {
                    "tool_name": r[0],
                    "arguments": r[1],
                    "result": r[2],
                    "success": r[3],
                    "created_at": r[4].isoformat() if r[4] else None,
                }
                for r in l_rows
            ],
        }

    def append_policy_gap(
        self,
        *,
        call_id: str,
        question: str,
        normalized_topic: str,
        language: str,
        handoff_reason: str,
    ) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO policy_gaps (call_id, question, normalized_topic, language, handoff_reason)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (call_id, question, normalized_topic, language, handoff_reason),
                )
            conn.commit()

    def list_policy_gaps(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, call_id, question, normalized_topic, language, handoff_reason, created_at
                    FROM policy_gaps
                    ORDER BY created_at DESC
                    """
                )
                rows = cur.fetchall()
        return [
            {
                "id": r[0],
                "call_id": r[1],
                "question": r[2],
                "normalized_topic": r[3],
                "language": r[4],
                "handoff_reason": r[5],
                "created_at": r[6].isoformat() if r[6] else None,
            }
            for r in rows
        ]

    def get_policy_gap_drafts(self) -> dict[str, str]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT topic_key, draft_text FROM policy_gap_drafts")
                rows = cur.fetchall()
        return {str(r[0]): str(r[1]) for r in rows}

    def save_policy_gap_draft(self, topic_key: str, title: str, draft_text: str) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO policy_gap_drafts (topic_key, title, draft_text, updated_at)
                    VALUES (%s, %s, %s, NOW())
                    ON CONFLICT (topic_key) DO UPDATE SET
                        title = EXCLUDED.title,
                        draft_text = EXCLUDED.draft_text,
                        updated_at = NOW()
                    """,
                    (topic_key, title, draft_text),
                )
            conn.commit()
