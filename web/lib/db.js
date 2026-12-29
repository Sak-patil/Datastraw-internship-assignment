import { Pool } from "pg";
import { ensureServerEnv } from "@/lib/server-env";

export const SEED_ORDERS = [
  {
    order_id: "ORD-101",
    customer_name: "Priya Sharma",
    phone_last4: "4321",
    item: "Vitamin C Serum (30ml)",
    amount_inr: 699,
    payment_method: "Prepaid",
    status: "Out for Delivery",
    courier: "BlueDart",
    tracking_id: "BD-982103",
    delivery_days_ago: null,
    notes: "BlueDart BD-982103, expected 6 PM today",
  },
  {
    order_id: "ORD-102",
    customer_name: "Rahul Verma",
    phone_last4: "8890",
    item: "Hydrating Sunscreen SPF 50",
    amount_inr: 499,
    payment_method: "Prepaid",
    status: "Delivered",
    courier: "Delhivery",
    tracking_id: "DL-441029",
    delivery_days_ago: 14,
    notes: "Delhivery DL-441029, 14 days ago",
  },
  {
    order_id: "ORD-103",
    customer_name: "Ananya Patel",
    phone_last4: "1177",
    item: "Green Tea Face Wash + Toner",
    amount_inr: 850,
    payment_method: "COD",
    status: "Processing",
    courier: null,
    tracking_id: null,
    delivery_days_ago: null,
    notes: "Ordered 3 hours ago",
  },
  {
    order_id: "ORD-104",
    customer_name: "Karan Mehta",
    phone_last4: "5602",
    item: "Night Repair Cream",
    amount_inr: 1250,
    payment_method: "Prepaid",
    status: "Delivered",
    courier: "BlueDart",
    tracking_id: "BD-982377",
    delivery_days_ago: 3,
    notes: "BlueDart BD-982377, 3 days ago",
  },
  {
    order_id: "ORD-105",
    customer_name: "Sneha Iyer",
    phone_last4: "7345",
    item: "Skincare Gift Box",
    amount_inr: 2799,
    payment_method: "Prepaid",
    status: "Shipped",
    courier: "Delhivery",
    tracking_id: "DL-441506",
    delivery_days_ago: null,
    notes: "Delhivery DL-441506, in 2 days",
  },
  {
    order_id: "ORD-106",
    customer_name: "Imran Khan",
    phone_last4: "2468",
    item: "Rose Toner (glass bottle)",
    amount_inr: 450,
    payment_method: "COD",
    status: "Delivered",
    courier: "BlueDart",
    tracking_id: "BD-982410",
    delivery_days_ago: 1,
    notes: "BlueDart BD-982410, yesterday",
  },
];

const ORDERS_TABLE_SQL = `
CREATE TABLE IF NOT EXISTS orders (
  order_id TEXT PRIMARY KEY,
  customer_name TEXT NOT NULL,
  phone_last4 TEXT NOT NULL,
  item TEXT NOT NULL,
  amount_inr INTEGER NOT NULL,
  payment_method TEXT NOT NULL,
  status TEXT NOT NULL,
  courier TEXT,
  tracking_id TEXT,
  delivery_days_ago INTEGER,
  notes TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
`;

const globalForDb = globalThis;

export function getPool() {
  ensureServerEnv();
  const connectionString = (process.env.DATABASE_URL || "").trim();
  if (!connectionString) {
    throw new Error("Missing DATABASE_URL environment variable.");
  }

  if (!globalForDb.__ariaPgPool) {
    globalForDb.__ariaPgPool = new Pool({
      connectionString,
      ssl: { rejectUnauthorized: false },
      max: 5,
      idleTimeoutMillis: 30000,
      connectionTimeoutMillis: 5000,
    });
  }
  return globalForDb.__ariaPgPool;
}

async function upsertSeedOrders(client) {
  for (const o of SEED_ORDERS) {
    await client.query(
      `INSERT INTO orders (
        order_id, customer_name, phone_last4, item, amount_inr,
        payment_method, status, courier, tracking_id, delivery_days_ago, notes
      ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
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
        updated_at = NOW()`,
      [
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
      ]
    );
  }
}

export async function listOrders() {
  const pool = getPool();
  await pool.query(ORDERS_TABLE_SQL);
  const { rows: countRows } = await pool.query("SELECT COUNT(*)::int AS count FROM orders");
  if (countRows[0].count === 0) {
    const client = await pool.connect();
    try {
      await client.query("BEGIN");
      await upsertSeedOrders(client);
      await client.query("COMMIT");
    } catch (err) {
      await client.query("ROLLBACK");
      throw err;
    } finally {
      client.release();
    }
  }
  const { rows } = await pool.query(
    `SELECT order_id, customer_name, phone_last4, item, amount_inr,
            payment_method, status, courier, tracking_id, delivery_days_ago, notes
     FROM orders ORDER BY order_id`
  );
  return rows;
}

export const DEFAULT_SETTINGS = {
  speed: 1.0,
  tone: "Friendly",
  voice: "priya",
  language: "Auto",
  reply_length: "Short",
  custom_instructions: "",
};

const SETTINGS_TABLE_SQL = `
CREATE TABLE IF NOT EXISTS settings (
  id INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),
  speed DOUBLE PRECISION NOT NULL DEFAULT 1.0,
  tone TEXT NOT NULL DEFAULT 'Friendly',
  voice TEXT NOT NULL DEFAULT 'priya',
  language TEXT NOT NULL DEFAULT 'Auto',
  reply_length TEXT NOT NULL DEFAULT 'Short',
  custom_instructions TEXT NOT NULL DEFAULT '',
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
`;

const VALID_TONES = new Set(["Friendly", "Formal", "Empathetic"]);
const VALID_VOICES = new Set(["priya", "ritu", "simran"]);
const VALID_LANGUAGES = new Set(["Auto", "English", "Hindi", "Hinglish"]);
const VALID_LENGTHS = new Set(["Short", "Detailed"]);

export function sanitizeSettings(input = {}) {
  const speedNum = Number(input.speed ?? DEFAULT_SETTINGS.speed);
  const speed = Number.isFinite(speedNum)
    ? Math.round(Math.max(0.7, Math.min(1.3, speedNum)) * 100) / 100
    : DEFAULT_SETTINGS.speed;
  const tone = VALID_TONES.has(input.tone) ? input.tone : DEFAULT_SETTINGS.tone;
  const voice = VALID_VOICES.has(input.voice) ? input.voice : DEFAULT_SETTINGS.voice;
  const language = VALID_LANGUAGES.has(input.language)
    ? input.language
    : DEFAULT_SETTINGS.language;
  const reply_length = VALID_LENGTHS.has(input.reply_length)
    ? input.reply_length
    : DEFAULT_SETTINGS.reply_length;
  const custom_instructions = String(input.custom_instructions ?? "").slice(0, 1000);
  return { speed, tone, voice, language, reply_length, custom_instructions };
}

export async function getSettings() {
  const pool = getPool();
  await pool.query(SETTINGS_TABLE_SQL);
  await pool.query("INSERT INTO settings (id) VALUES (1) ON CONFLICT (id) DO NOTHING");
  const { rows } = await pool.query(
    `SELECT speed, tone, voice, language, reply_length, custom_instructions
     FROM settings WHERE id = 1`
  );
  return rows[0] ? sanitizeSettings(rows[0]) : { ...DEFAULT_SETTINGS };
}

export async function updateSettings(partial = {}) {
  const current = await getSettings();
  const merged = sanitizeSettings({ ...current, ...partial });
  const pool = getPool();
  await pool.query(
    `INSERT INTO settings (id, speed, tone, voice, language, reply_length, custom_instructions, updated_at)
     VALUES (1, $1, $2, $3, $4, $5, $6, NOW())
     ON CONFLICT (id) DO UPDATE SET
       speed = EXCLUDED.speed,
       tone = EXCLUDED.tone,
       voice = EXCLUDED.voice,
       language = EXCLUDED.language,
       reply_length = EXCLUDED.reply_length,
       custom_instructions = EXCLUDED.custom_instructions,
       updated_at = NOW()`,
    [
      merged.speed,
      merged.tone,
      merged.voice,
      merged.language,
      merged.reply_length,
      merged.custom_instructions,
    ]
  );
  return merged;
}

export async function resetSettings() {
  return updateSettings(DEFAULT_SETTINGS);
}

const CALLS_TABLES_SQL = `
CREATE SEQUENCE IF NOT EXISTS call_seq START 1;
CREATE TABLE IF NOT EXISTS calls (
  call_id TEXT PRIMARY KEY,
  room_name TEXT,
  customer_intent TEXT NOT NULL DEFAULT 'GENERAL_INQUIRY',
  order_id TEXT,
  customer_verified BOOLEAN NOT NULL DEFAULT FALSE,
  resolution_status TEXT NOT NULL DEFAULT 'IN_PROGRESS',
  tools_used JSONB NOT NULL DEFAULT '[]'::jsonb,
  handed_off_to_human BOOLEAN NOT NULL DEFAULT FALSE,
  handoff_reason TEXT,
  handoff_summary TEXT,
  language TEXT NOT NULL DEFAULT 'English',
  customer_sentiment TEXT NOT NULL DEFAULT 'NEUTRAL',
  voice_settings JSONB NOT NULL DEFAULT '{}'::jsonb,
  call_summary TEXT NOT NULL DEFAULT '',
  started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  ended_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS transcripts (
  id BIGSERIAL PRIMARY KEY,
  call_id TEXT NOT NULL REFERENCES calls(call_id) ON DELETE CASCADE,
  speaker TEXT NOT NULL,
  text TEXT NOT NULL,
  response_ms INTEGER,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS tool_logs (
  id BIGSERIAL PRIMARY KEY,
  call_id TEXT NOT NULL REFERENCES calls(call_id) ON DELETE CASCADE,
  tool_name TEXT NOT NULL,
  arguments JSONB NOT NULL DEFAULT '{}'::jsonb,
  result TEXT NOT NULL,
  success BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
`;

export async function listCalls(limit = 30) {
  const pool = getPool();
  await pool.query(CALLS_TABLES_SQL);
  const { rows } = await pool.query(
    `SELECT call_id, customer_intent, order_id, customer_verified,
            resolution_status, tools_used, handed_off_to_human,
            language, customer_sentiment, voice_settings, call_summary,
            started_at, ended_at
     FROM calls
     ORDER BY started_at DESC
     LIMIT $1`,
    [limit]
  );
  return rows;
}

export async function getCallDetail(callId) {
  const pool = getPool();
  await pool.query(CALLS_TABLES_SQL);
  const { rows: callRows } = await pool.query(
    `SELECT call_id, customer_intent, order_id, customer_verified,
            resolution_status, tools_used, handed_off_to_human,
            handoff_reason, handoff_summary, language, customer_sentiment,
            voice_settings, call_summary, started_at, ended_at
     FROM calls WHERE call_id = $1`,
    [callId]
  );
  if (!callRows[0]) return null;

  const { rows: transcripts } = await pool.query(
    `SELECT id, speaker, text, response_ms, created_at
     FROM transcripts WHERE call_id = $1 ORDER BY id ASC`,
    [callId]
  );
  const { rows: toolLogs } = await pool.query(
    `SELECT id, tool_name, arguments, result, success, created_at
     FROM tool_logs WHERE call_id = $1 ORDER BY id ASC`,
    [callId]
  );

  return {
    call: callRows[0],
    transcripts,
    tool_logs: toolLogs,
  };
}

const POLICY_GAPS_TABLES_SQL = `
CREATE TABLE IF NOT EXISTS policy_gaps (
  id BIGSERIAL PRIMARY KEY,
  call_id TEXT,
  question TEXT NOT NULL,
  normalized_topic TEXT,
  language TEXT NOT NULL DEFAULT 'English',
  handoff_reason TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS policy_gap_drafts (
  topic_key TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  draft_text TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
`;

export async function listPolicyGapsAndDrafts() {
  const pool = getPool();
  await pool.query(POLICY_GAPS_TABLES_SQL);
  const { rows: gapRows } = await pool.query(
    `SELECT id, call_id, question, normalized_topic, language, handoff_reason, created_at
     FROM policy_gaps
     ORDER BY created_at DESC`
  );
  const { rows: draftRows } = await pool.query(
    `SELECT topic_key, title, draft_text, updated_at FROM policy_gap_drafts`
  );
  const draftsByTopic = {};
  for (const d of draftRows) {
    draftsByTopic[d.topic_key] = d;
  }
  return { gapRows, draftsByTopic };
}

export async function savePolicyGapDraft({ topic_key, title, draft_text }) {
  const pool = getPool();
  await pool.query(POLICY_GAPS_TABLES_SQL);
  await pool.query(
    `INSERT INTO policy_gap_drafts (topic_key, title, draft_text, updated_at)
     VALUES ($1, $2, $3, NOW())
     ON CONFLICT (topic_key) DO UPDATE SET
       title = EXCLUDED.title,
       draft_text = EXCLUDED.draft_text,
       updated_at = NOW()`,
    [String(topic_key).slice(0, 120), String(title).slice(0, 200), String(draft_text).slice(0, 2000)]
  );
}

export async function resetDemoOrders() {
  const pool = getPool();
  await pool.query(ORDERS_TABLE_SQL);
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    await client.query("DELETE FROM orders");
    await upsertSeedOrders(client);
    await client.query("COMMIT");
  } catch (err) {
    await client.query("ROLLBACK");
    throw err;
  } finally {
    client.release();
  }
  return listOrders();
}
