"""Cross-language Policy Gap Radar classification and grouping logic.

Draft policies generated or edited here are strictly for manager review/export
and are NEVER automatically applied to Aria's runtime prompt or settings.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from agent.tools.validators import _DEVANAGARI_DIGITS

_TOPIC_RULES: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    (
        "international_shipping",
        "International Shipping",
        "Currently Aura Skincare ships only within India (3-5 business days; free on orders of Rs 499 and above, else Rs 50). International shipping is not available yet.",
        (
            "abroad",
            "international",
            "overseas",
            "foreign",
            "outside india",
            "global shipping",
            "bahar",
            "videsh",
            "out of india",
            "विदेश",
            "बाहर",
            "अंतरराष्ट्रीय",
            "usa",
            "uk",
            "dubai",
            "canada",
        ),
    ),
    (
        "product_certifications",
        "Ingredients & Certifications (Vegan / Cruelty-Free)",
        "Add verified cruelty-free, vegan, paraben-free, or dermatological certification details for each Aura Skincare SKU here after brand team approval.",
        (
            "vegan",
            "cruelty",
            "halal",
            "organic",
            "paraben",
            "sulfate",
            "sulphate",
            "chemical",
            "ingredients",
            "certified",
            "certification",
        ),
    ),
    (
        "pregnancy_nursing_safety",
        "Pregnancy & Sensitive-Skin Suitability",
        "Aria does not provide medical advice; clarify whether specific Aura Skincare formulations require dermatologist consultation during pregnancy or nursing.",
        (
            "pregnan",
            "breastfeed",
            "nursing",
            "lactat",
            "baby",
            "toddler",
            "garbh",
            "गर्भावस्था",
        ),
    ),
    (
        "wholesale_bulk_orders",
        "Wholesale & Bulk Orders",
        "Specify minimum order quantity, B2B/salon pricing, and partner contact email for bulk or wholesale inquiries.",
        ("wholesale", "bulk", "distributor", "resell", "franchise", "salon", "thok", "थोक"),
    ),
    (
        "physical_stores",
        "Offline Retail Stores & Marketplaces",
        "List official offline retail partners or verified marketplace storefronts where Aura Skincare products are sold.",
        ("store", "offline", "shop", "nykaa", "amazon", "flipkart", "dukan", "दुकान", "mall"),
    ),
    (
        "gift_wrapping",
        "Gift Wrapping & Custom Notes",
        "Clarify whether gift wrapping or personalized message cards are available for Skincare Gift Box and prepaid orders.",
        ("gift wrap", "gift message", "custom note", "wrapping", "gift box note"),
    ),
)


def detect_gap_language(text: str) -> str:
    """Detect English, Hindi, or Hinglish for an unanswered customer question."""
    has_devanagari = bool(re.search(r"[\u0900-\u097F]", text or ""))
    has_hinglish = bool(
        re.search(
            r"\b(mera|meri|kya|hai|hain|haan|nahi|kar|karte|karna|chahiye|aap|kaise|kab|bahar|videsh|bhej)\b",
            (text or "").lower(),
        )
    )
    has_latin = bool(re.search(r"[a-zA-Z]", text or ""))
    if (has_devanagari and has_latin) or has_hinglish:
        return "Hinglish"
    if has_devanagari:
        return "Hindi"
    return "English"


def classify_policy_gap(question: str, summary: str = "") -> tuple[str, str, str]:
    """Return (topic_key, topic_title, suggested_draft) for an uncovered question."""
    combined = f"{question} {summary}".translate(_DEVANAGARI_DIGITS).lower().strip()
    for topic_key, title, draft, keywords in _TOPIC_RULES:
        if any(kw in combined for kw in keywords):
            return topic_key, title, draft

    tokens = [
        t
        for t in re.findall(r"[a-z0-9]+", combined)
        if len(t) > 2 and t not in {"the", "and", "for", "you", "your", "are", "does", "can", "about", "aura", "skincare"}
    ]
    slug = "_".join(tokens[:4]) if tokens else "uncovered_inquiry"
    title = " ".join(tokens[:4]).title() if tokens else "Uncovered Inquiry"
    draft = (
        f"Define Aura Skincare's official support policy for '{title}' after manager review."
    )
    return slug, title, draft


def group_policy_gaps(
    rows: list[dict[str, Any]], drafts: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    """Aggregate raw policy_gaps rows by normalized_topic across languages."""
    grouped: dict[str, dict[str, Any]] = {}
    draft_overrides = drafts or {}

    for row in rows:
        question = str(row.get("question") or "")
        topic_key = str(row.get("normalized_topic") or "").strip()
        if not topic_key:
            topic_key, title, default_draft = classify_policy_gap(question)
        else:
            _, title, default_draft = classify_policy_gap(question)
            for rule_key, rule_title, rule_draft, _ in _TOPIC_RULES:
                if rule_key == topic_key:
                    title, default_draft = rule_title, rule_draft
                    break

        entry = grouped.setdefault(
            topic_key,
            {
                "topic_key": topic_key,
                "title": title,
                "count": 0,
                "languages": [],
                "call_ids": [],
                "handoff_count": 0,
                "questions": [],
                "draft_policy": draft_overrides.get(topic_key, default_draft),
                "latest_at": row.get("created_at"),
            },
        )

        entry["count"] += 1
        lang = str(row.get("language") or "English")
        if lang not in entry["languages"]:
            entry["languages"].append(lang)
        cid = str(row.get("call_id") or "")
        if cid and cid not in entry["call_ids"]:
            entry["call_ids"].append(cid)
        if row.get("handoff_reason"):
            entry["handoff_count"] += 1
        entry["questions"].append(
            {
                "question": question,
                "language": lang,
                "call_id": cid,
                "handoff_reason": row.get("handoff_reason"),
                "created_at": row.get("created_at"),
            }
        )
        if row.get("created_at") and (
            not entry["latest_at"] or str(row["created_at"]) > str(entry["latest_at"])
        ):
            entry["latest_at"] = row["created_at"]

    return sorted(grouped.values(), key=lambda g: (-g["count"], g["topic_key"]))
