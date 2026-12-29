"""Order database repositories (Neon PostgreSQL + offline InMemory for unit tests)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Protocol

import psycopg

from agent.database.seed import SEED_ORDERS, OrderRecord

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


class OrderRepository(Protocol):
    def get_order(self, order_id: str) -> OrderRecord | None: ...
    def list_orders(self) -> list[OrderRecord]: ...
    def update_order_status(self, order_id: str, new_status: str) -> OrderRecord | None: ...
    def reset_demo_orders(self) -> list[OrderRecord]: ...
    def get_settings(self) -> dict: ...


DEFAULT_SETTINGS: dict = {
    "speed": 1.0,
    "tone": "Friendly",
    "voice": "priya",
    "language": "Auto",
    "reply_length": "Short",
    "custom_instructions": "",
}


class InMemoryOrderRepository:
    """Deterministic in-memory repository seeded with the 6 demo orders for fast offline tests."""

    def __init__(self) -> None:
        self._orders: dict[str, OrderRecord] = {o.order_id: o for o in SEED_ORDERS}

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

    def get_settings(self) -> dict:
        return dict(DEFAULT_SETTINGS)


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

    def get_settings(self) -> dict:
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
