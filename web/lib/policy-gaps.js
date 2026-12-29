const TOPIC_RULES = [
  {
    topic_key: "international_shipping",
    title: "International Shipping",
    draft:
      "Currently Aura Skincare ships only within India (3-5 business days; free on orders of Rs 499 and above, else Rs 50). International shipping is not available yet.",
    keywords: [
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
    ],
  },
  {
    topic_key: "product_certifications",
    title: "Ingredients & Certifications (Vegan / Cruelty-Free)",
    draft:
      "Add verified cruelty-free, vegan, paraben-free, or dermatological certification details for each Aura Skincare SKU here after brand team approval.",
    keywords: [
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
    ],
  },
  {
    topic_key: "pregnancy_nursing_safety",
    title: "Pregnancy & Sensitive-Skin Suitability",
    draft:
      "Aria does not provide medical advice; clarify whether specific Aura Skincare formulations require dermatologist consultation during pregnancy or nursing.",
    keywords: [
      "pregnan",
      "breastfeed",
      "nursing",
      "lactat",
      "baby",
      "toddler",
      "garbh",
      "गर्भावस्था",
    ],
  },
  {
    topic_key: "wholesale_bulk_orders",
    title: "Wholesale & Bulk Orders",
    draft:
      "Specify minimum order quantity, B2B/salon pricing, and partner contact email for bulk or wholesale inquiries.",
    keywords: ["wholesale", "bulk", "distributor", "resell", "franchise", "salon", "thok", "थोक"],
  },
  {
    topic_key: "physical_stores",
    title: "Offline Retail Stores & Marketplaces",
    draft:
      "List official offline retail partners or verified marketplace storefronts where Aura Skincare products are sold.",
    keywords: ["store", "offline", "shop", "nykaa", "amazon", "flipkart", "dukan", "दुकान", "mall"],
  },
  {
    topic_key: "gift_wrapping",
    title: "Gift Wrapping & Custom Notes",
    draft:
      "Clarify whether gift wrapping or personalized message cards are available for Skincare Gift Box and prepaid orders.",
    keywords: ["gift wrap", "gift message", "custom note", "wrapping", "gift box note"],
  },
];

export function classifyTopic(question, fallbackKey = "") {
  const lowered = String(question || "").toLowerCase();
  if (fallbackKey) {
    const matched = TOPIC_RULES.find((r) => r.topic_key === fallbackKey);
    if (matched) return matched;
  }
  const byKeyword = TOPIC_RULES.find((r) =>
    r.keywords.some((kw) => lowered.includes(kw))
  );
  if (byKeyword) return byKeyword;

  const key = fallbackKey || "uncovered_inquiry";
  const title = key
    .split("_")
    .filter(Boolean)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
  return {
    topic_key: key,
    title: title || "Uncovered Inquiry",
    draft: `Define Aura Skincare's official support policy for '${title || "Uncovered Inquiry"}' after manager review.`,
  };
}

export function groupPolicyGaps(rows = [], draftsByTopic = {}) {
  const groups = new Map();

  for (const row of rows) {
    const meta = classifyTopic(row.question, row.normalized_topic);
    const key = meta.topic_key;

    if (!groups.has(key)) {
      groups.set(key, {
        topic_key: key,
        title: draftsByTopic[key]?.title || meta.title,
        count: 0,
        languages: [],
        call_ids: [],
        handoff_count: 0,
        questions: [],
        draft_policy: draftsByTopic[key]?.draft_text ?? meta.draft,
        latest_at: row.created_at || null,
      });
    }

    const entry = groups.get(key);
    entry.count += 1;

    const lang = row.language || "English";
    if (!entry.languages.includes(lang)) entry.languages.push(lang);

    if (row.call_id && !entry.call_ids.includes(row.call_id)) {
      entry.call_ids.push(row.call_id);
    }
    if (row.handoff_reason) {
      entry.handoff_count += 1;
    }

    entry.questions.push({
      id: row.id,
      question: row.question,
      language: lang,
      call_id: row.call_id,
      handoff_reason: row.handoff_reason,
      created_at: row.created_at,
    });

    if (row.created_at && (!entry.latest_at || String(row.created_at) > String(entry.latest_at))) {
      entry.latest_at = row.created_at;
    }
  }

  return Array.from(groups.values()).sort(
    (a, b) => b.count - a.count || a.topic_key.localeCompare(b.topic_key)
  );
}
