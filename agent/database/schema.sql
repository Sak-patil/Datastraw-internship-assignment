-- Aria AI Voice Agent (Aura Skincare) PostgreSQL Schema

CREATE SEQUENCE IF NOT EXISTS call_seq START 1;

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
