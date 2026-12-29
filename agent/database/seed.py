"""Exact 6 Aura Skincare demo orders and default settings."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OrderRecord:
    order_id: str
    customer_name: str
    phone_last4: str
    item: str
    amount_inr: int
    payment_method: str
    status: str
    courier: str | None
    tracking_id: str | None
    delivery_days_ago: int | None
    notes: str


SEED_ORDERS: tuple[OrderRecord, ...] = (
    OrderRecord(
        order_id="ORD-101",
        customer_name="Priya Sharma",
        phone_last4="4321",
        item="Vitamin C Serum (30ml)",
        amount_inr=699,
        payment_method="Prepaid",
        status="Out for Delivery",
        courier="BlueDart",
        tracking_id="BD-982103",
        delivery_days_ago=None,
        notes="BlueDart BD-982103, expected 6 PM today",
    ),
    OrderRecord(
        order_id="ORD-102",
        customer_name="Rahul Verma",
        phone_last4="8890",
        item="Hydrating Sunscreen SPF 50",
        amount_inr=499,
        payment_method="Prepaid",
        status="Delivered",
        courier="Delhivery",
        tracking_id="DL-441029",
        delivery_days_ago=14,
        notes="Delhivery DL-441029, 14 days ago",
    ),
    OrderRecord(
        order_id="ORD-103",
        customer_name="Ananya Patel",
        phone_last4="1177",
        item="Green Tea Face Wash + Toner",
        amount_inr=850,
        payment_method="COD",
        status="Processing",
        courier=None,
        tracking_id=None,
        delivery_days_ago=None,
        notes="Ordered 3 hours ago",
    ),
    OrderRecord(
        order_id="ORD-104",
        customer_name="Karan Mehta",
        phone_last4="5602",
        item="Night Repair Cream",
        amount_inr=1250,
        payment_method="Prepaid",
        status="Delivered",
        courier="BlueDart",
        tracking_id="BD-982377",
        delivery_days_ago=3,
        notes="BlueDart BD-982377, 3 days ago",
    ),
    OrderRecord(
        order_id="ORD-105",
        customer_name="Sneha Iyer",
        phone_last4="7345",
        item="Skincare Gift Box",
        amount_inr=2799,
        payment_method="Prepaid",
        status="Shipped",
        courier="Delhivery",
        tracking_id="DL-441506",
        delivery_days_ago=None,
        notes="Delhivery DL-441506, in 2 days",
    ),
    OrderRecord(
        order_id="ORD-106",
        customer_name="Imran Khan",
        phone_last4="2468",
        item="Rose Toner (glass bottle)",
        amount_inr=450,
        payment_method="COD",
        status="Delivered",
        courier="BlueDart",
        tracking_id="BD-982410",
        delivery_days_ago=1,
        notes="BlueDart BD-982410, yesterday",
    ),
)
