# Aria — Aura Skincare AI Voice Support Agent

Aria is a browser-based, real-time multilingual voice support agent for **Aura Skincare**, built with **LiveKit Agents (Python)**, **Next.js (JavaScript + Tailwind)**, **Deepgram Nova-3**, **Google Gemini Flash-Lite**, **Sarvam Bulbul TTS**, and **Neon PostgreSQL**. It includes a live **Voice Control Panel**, **Python-enforced order guardrails**, **structured call records**, and **Policy Gap Radar** (Option E).

- **Live App:** https://datastraw-internship-assignment.vercel.app/
- **Manager Radar Page:** https://datastraw-internship-assignment.vercel.app/radar

---

## Architecture

![Aria Voice Support Agent Pipeline](docs/pipeline.png)

```mermaid
flowchart LR
    Browser["Chrome Browser (Next.js UI)"] <-->|WebRTC Audio + aria.events/aria.settings| LiveKit["LiveKit Cloud Room"]
    Browser -->|HTTPS REST /api/token, /api/orders, /api/settings, /api/calls, /api/policy-gaps| Vercel["Vercel Next.js Server"]
    LiveKit <-->|Audio Stream| Agent["Python Worker (LiveKit Cloud Build)"]
    Agent -->|Local CPU VAD| Silero["Silero VAD"]
    Agent -->|Streaming STT| Deepgram["Deepgram Nova-3 (multi)"]
    Agent -->|Streaming LLM + Tools| Gemini["Google Gemini 3.5 Flash-Lite"]
    Agent -->|WebSocket TTS + pace| Sarvam["Sarvam Bulbul v3"]
    Vercel <-->|SQL| Neon["Neon PostgreSQL"]
    Agent <-->|SQL| Neon
```

---

## Option E — Policy Gap Radar (Why We Chose It)
- **The problem:** Online D2C support teams miss recurring product and policy questions that an AI agent cannot answer—especially when customers ask the same question across English, Hindi, and Hinglish.
- **Who it helps & why:** Support managers get a dedicated `/radar` view that aggregates unanswered `NOT_COVERED` questions across languages (showing count, languages, call IDs, and handoff counts) with editable, exportable policy drafts—while guaranteeing drafts **never** alter Aria's live knowledge without explicit manager approval.

---

## Key Features
- **Hands-free Multilingual Voice:** Understands English, Hindi, and Hinglish (`nova-3` + `bulbul:v3`) and replies in the caller's language; handles interruptions while filtering brief coughs/noise (`false_interruption_timeout=1.5s`, `resume_false_interruption=True`), and checks in once on silence before ending politely.
- **Python-Enforced Order Tools:**
  - `get_order_details(order_id, phone_last4)`: Normalizes spoken numbers (`"one zero three"`, `"ek sau teen"` → `ORD-103`), shares nothing unless both match, never leaks which field failed, and locks out after 5 failed attempts.
  - `cancel_order(order_id)`: Enforces session verification, `Processing`-only status (`Shipped` / `Out for Delivery` refused with door-refusal hint), and two-turn explicit `"yes"` confirmation in Python (`pending_cancel_turn`).
  - `transfer_to_human(reason, summary)`: Simulated handoff for damaged items, human requests, or uncovered policies with live UI handoff card.
- **Voice Control Panel:** Live mid-call **Speed** (`0.7x`–`1.3x`) and **Tone** (`Friendly` / `Formal` / `Empathetic`), **3 Voices** (`Priya`, `Ritu`, `Simran`) with cached server preview, **Language**, **Reply length**, **Custom instructions** (non-overridable policies), Neon persistence, and **Reset to default**.
- **Call Records & History:** Live transcript with timestamps and per-reply latency (`ms`), sequential `CALL-XXXX` structured JSON records, tool logs, and clear error banners (`Microphone Blocked`, `Rate Limit`, `Provider Unavailable`).

---

## Local Setup

### 1. Environment Variables
Copy `.env.example` to `.env` at the repository root and fill in your keys:

```bash
cp .env.example .env
```

Required variables:
- `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`
- `DEEPGRAM_API_KEY`
- `GOOGLE_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`
- `SARVAM_API_KEY`, `SARVAM_TTS_MODEL=bulbul:v3`
- `DATABASE_URL` (Neon PostgreSQL `?sslmode=require`)

### 2. Python Voice Worker (`agent/`)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\python.exe -m agent.main dev
```

### 3. Next.js Web App (`web/`)
```powershell
cd web
npm install
npm run dev
```
Open `http://localhost:3000` in Chrome.

---

## Deployment
- **Frontend (`web/` on Vercel Hobby):** Import GitHub repo with **Root Directory = `web`**, and set `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `DATABASE_URL`, `SARVAM_API_KEY`, and `SARVAM_TTS_MODEL` in Vercel Environment Variables.
- **Agent (`agent/` on LiveKit Cloud Build):**
  ```powershell
  lk cloud auth
  lk agent deploy --secrets-file .env --ignore-empty-secrets
  ```

---

## Limitations & What Is Missing
- **Simulated human handoff:** `transfer_to_human` displays a handoff card in the manager UI rather than routing to a live ticketing/SIP queue.
- **4-digit phone verification trade-off:** Follows the assessment's no-login design; production systems would add SMS/WhatsApp OTP before `cancel_order`.
- **Free-tier constraints:** LiveKit Build (1,000 agent min/month, 5 concurrent sessions), Gemini free-tier RPM limits, Neon scale-to-zero cold start after 5 min idle, and in-memory per-instance rate limiting on Vercel serverless routes.
- **Voice & Language control scope:** Changing **Voice** or **Language** applies from the next call (`Applies from next call`), while Speed, Tone, Reply length, and Custom instructions update mid-call.
