# NOTES.md: Engineering Notes & Lessons Learned

## Stage 0: Setup and Risk Test (2026-12-29)

### What We Built & Why
- **Repo & secret hygiene** ([.gitignore](.gitignore), [.env.example](.env.example), [.env](.env)): Separated secret keys from tracked code so API keys never leak into Git or browser bundles.
- **Config loader** ([agent/config.py](agent/config.py)): Centralized `.env` parsing and required-key validation at startup (`load_config()`), keeping provider model names (`GEMINI_MODEL`, `SARVAM_TTS_MODEL`) configurable without code edits.
- **Minimal voice pipeline** ([agent/main.py](agent/main.py)): Wired `Silero VAD` → `Deepgram Nova-3 (multi)` → `Google Gemini 3.5 Flash-Lite` → `Sarvam Bulbul v3 (priya)` inside LiveKit `AgentSession`, with a temporary `set_speech_speed` tool and latency logging.
- **Automated checks** ([agent/tests/smoke_providers.py](agent/tests/smoke_providers.py), [agent/tests/test_config.py](agent/tests/test_config.py)): Verified provider auth, `0.7x` vs `1.3x` audio duration difference, multilingual STT, and TTFT/TTFB latencies before building the UI.

### Key Concepts
- **Pipeline roles:** LiveKit handles WebRTC audio transport, VAD/turn orchestration, and interruption handling. STT (`Deepgram`) converts speech to text; LLM (`Gemini`) receives `instructions` + tool schemas + history and generates text/tool calls; TTS (`Sarvam`) speaks Gemini's text.
- **`prewarm()` vs `entrypoint()`:** `prewarm()` runs once when the worker boots (loading `silero.VAD.load()` into memory once), while `entrypoint()` runs per call so callers don't pay model-load cold-start latency.
- **Cold-start vs warm reply latency:** First API connection (TLS + model/session warmup) is slower than warm turns over persistent connections (HTTP keep-alive / WebSocket).
- **Live option updates:** `sarvam.TTS.update_options(pace=...)` changes speech speed for the next reply without tearing down the LiveKit call.

### Errors, Root Causes & How We Caught Them
1. **`gemini-2.5-flash-lite` returned `404 NOT_FOUND`** during the first live smoke test — Google retired `2.5-flash-lite` for new API keys and required `gemini-3.5-flash-lite`. Caught immediately by `smoke_providers.py`.
2. **Gemini warm TTFT was `3312 ms` (~3.3 s)** initially — `gemini-3.5-flash-lite` spent time in internal thinking before streaming tokens. Adding `thinking_config={"thinking_level": "minimal"}` dropped cold TTFT to `861 ms` and warm TTFT to `390 ms`. *(Note: Gemini 3.x uses `thinking_level`, whereas legacy 2.5 used `thinking_budget`.)*
3. **`sarvam.TTS` threw `RuntimeError: Attempted to use an http session outside of a job context`** in `smoke_providers.py` — LiveKit plugins expect a worker HTTP context unless wrapped in `async with utils.http_context.open():`.
4. **`pytest` failed with `ModuleNotFoundError: No module named 'agent'`** — `pytest.exe` didn't add the workspace root to `sys.path`; fixed by adding `pyproject.toml` with `pythonpath = ["."]`.

### Observed Limits & Trade-offs
- **REST vs WebSocket TTS:** REST `synthesize()` had `1.19–1.42 s` TTFB; `tts.stream()` over WebSocket dropped TTFB to `279–431 ms`.
- **Hindi digit homophones:** Synthetic TTS audio `"एक एक सात सात"` (`1177`) was transcribed by Deepgram as `177` in one synthetic sample — real mic testing and strict Python verification (`get_order_details`) are essential so Aria never guesses digits.
- **Free-tier bounds:** LiveKit Build (1,000 agent min/mo, 5 concurrent), Deepgram (\$200 credit), Gemini free tier (rate-limited RPM/RPD), Sarvam (₹1,000 credit), Neon (1 GB, 100 CU-hrs/mo, scales to zero after 5 min idle), Vercel Hobby (non-commercial, 10–15 s serverless timeout).

---

## Stage 1: Conversation, Browser UI & Early Deploy (2026-12-29)

### What We Built & Why
- **Next.js (JavaScript) + LiveKit Client UI** ([web/app/page.jsx](web/app/page.jsx), [web/components/CallPanel.jsx](web/components/CallPanel.jsx)): Provides hands-free Start/End Call, Mute toggle, `Listening` / `Thinking` / `Speaking` status badge (`useVoiceAssistant`), audio visualizer, and clear blocked-mic / connection error alerts.
- **Server-side Token Route** ([web/app/api/token/route.js](web/app/api/token/route.js), [web/lib/server-env.js](web/lib/server-env.js)): Mints a 10-minute LiveKit room JWT on the Next.js server so `LIVEKIT_API_SECRET` never enters the browser bundle.
- **Aria Prompt & Conversation Lifecycle** ([agent/prompts/aria.py](agent/prompts/aria.py), [agent/main.py](agent/main.py)): Enforces Aura Skincare persona, short spoken replies, language matching, cough/noise resistance (`false_interruption_timeout=1.5`, `resume_false_interruption=True`), and one-time silence check-in (`12 s`) followed by polite hangup (`+12 s`).
- **Cloud Deployment** ([Dockerfile](Dockerfile), [.dockerignore](.dockerignore), [requirements.txt](requirements.txt)): Deployed `web/` to Vercel Hobby (`https://datastraw-internship-assignment.vercel.app/`) and `agent/` to LiveKit Cloud (`CAW_L83fzWT2DZw3`).

### Key Concepts
- **Why Next.js (JS) over plain Vite React:** Next.js *is* React, and its `/api/*` server routes keep `LIVEKIT_API_SECRET` and `DATABASE_URL` off the client without hosting a separate backend server.
- **Local Silero VAD vs. Remote Turn Detector:** `turn_detection="vad"` + `interruption.mode="vad"` runs locally in the Python container for \$0 instead of spending LiveKit's \$2.50 Inference credit.
- **LiveKit Cloud Build & Docker:** LiveKit Cloud uses [Dockerfile](Dockerfile) remotely to run `python -m agent.main start` 24/7; [.dockerignore](.dockerignore) keeps `.env`, `.venv/`, and `web/` out of the image.

### Errors, Root Causes & How We Caught Them
1. **3.4 s reply latency on first browser call (`aria-call-9c800ebd`):** Agent logs showed `llm_ttft=703 ms + tts_ttfb=239 ms` (`~942 ms` total), but `eou=2503 ms` because default `turn-detector-v1` waited the full `max_endpointing_delay=2.5` s. Tightened `endpointing` (`min_delay=0.35`, `max_delay=0.85`) and switched to local `"vad"` mode.
2. **Greeting before caller audio ready:** Moved `ctx.wait_for_participant()` *before* `session.start(...)` so Aria greets only after the caller joins.
3. **Mute button was UI-only initially:** Wired `localParticipant.setMicrophoneEnabled(!nextMuted)` via `useLocalParticipant()`.
4. **`lk agent create` errors:** (a) Empty `APP_SESSION_SECRET` failed secret parsing (`--ignore-empty-secrets`), (b) `lk` scanned only the root folder for `livekit-agents` (added root `requirements.txt`), (c) un-commented note on line 24 of `.env` failed secret key validation.
5. **Vercel "Cloning from GitHub" trap:** Used *Import Git Repository* with Root Directory = `web` instead of template cloning.

### Limits & Remaining Manual Checks
- Live link verified end-to-end (`Start Call`, greeting, conversation); **cough-ignored** and **12 s + 12 s silence hangup** remain `[~]` in `PROGRESS.md` to save free API credits until final Stage 6 verification (or user check).

---

## Stage 2: Database, Seeded Orders, Tools & Guardrails (2026-12-29)

### What We Built & Why
- **Neon PostgreSQL Schema & Seeding** ([agent/database/schema.sql](agent/database/schema.sql), [seed.py](agent/database/seed.py), [repository.py](agent/database/repository.py), [web/lib/db.js](web/lib/db.js)): Created all 6 tables (`orders`, `settings`, `calls`, `transcripts`, `tool_logs`, `policy_gaps`) and seeded the exact 6 demo orders (`ORD-101`–`ORD-106`), with `Reset demo data` (`POST /api/orders/reset`).
- **Spoken Input Validators** ([agent/tools/validators.py](agent/tools/validators.py)): Normalizes spoken English/Hindi order IDs (`"one zero three"`, `"ek sau teen"`, `"एक सौ तीन"` → `"ORD-103"`) and 4-digit phone suffixes (`"double one double seven"` → `"1177"`), plus strict `is_clear_yes()` / `is_clear_no_or_uncertain()` classifiers.
- **Python-Enforced Tool Guardrails** ([agent/services/order_service.py](agent/services/order_service.py), [agent/main.py](agent/main.py)):
  - `get_order_details(order_id, phone_last4)`: Shares nothing unless both match; never reveals which field failed; locks `verified_order_id` in Python `CallSessionState`.
  - `cancel_order(order_id)`: Refuses unverified callers and non-`Processing` orders (returning door-refusal hint for `Shipped`/`Out for Delivery`). First call marks `pending_cancel_order_id` + `pending_cancel_turn`; second call cancels in Neon only on a **later** customer turn with an unambiguous yes.
  - `transfer_to_human(reason, summary)`: Records simulated handoff (`Customer` or `"Unverified"`, `Order`, `Reason`, `Summary`) and pushes `human_handoff` / `order_updated` events over LiveKit data channel (`aria.events`).
- **UI & APIs** ([web/components/TestHelperBox.jsx](web/components/TestHelperBox.jsx), [HandoffCard.jsx](web/components/HandoffCard.jsx), [CallPanel.jsx](web/components/CallPanel.jsx), [page.jsx](web/app/page.jsx)): Live 6-order helper box with status badges, reset button, and real-time handoff card.

### Key Concepts
- **Why guardrails live in Python, not just the prompt:** An LLM can be persuaded or hallucinate into calling `cancel_order` twice or cancelling a shipped order. Enforcing verification, `status == "Processing"`, and `user_turn_count > pending_cancel_turn` in Python guarantees policy cannot be bypassed.
- **Repository pattern (`InMemoryOrderRepository` vs `PostgresOrderRepository`):** Sharing one `OrderToolService` across both repositories lets `pytest` verify all 11 cases in `0.54 s` offline without touching Neon or spending AI credits.
- **`asyncio.to_thread` for DB calls:** Prevents synchronous `psycopg` queries from blocking the LiveKit audio event loop.

### Bugs Caught While Building
1. **`"O R D one zero three"` parsed `"o"` as `"0"` (`0103`):** Fixed in `validators.py` by stripping `o r d` / `ord` prefixes before digit conversion and adding Devanagari word mappings + `double`/`triple` digit handling.
2. **`ChatMessage.text_content` is a method, not a property:** Calling `getattr(item, "text_content", None)` returned a bound method; fixed in `agent/main.py` by calling `raw_text()` when `callable(raw_text)`.

---

## Stage 3: Voice Control Panel (2026-12-29)

### What We Built & Why
- **Neon Settings Persistence & APIs** ([web/lib/db.js](web/lib/db.js), [repository.py](agent/database/repository.py), [settings/route.js](web/app/api/settings/route.js), [settings/reset/route.js](web/app/api/settings/reset/route.js)): Persists `speed`, `tone`, `voice`, `language`, `reply_length`, and `custom_instructions` in Neon (`settings` table, `id=1`) with clamping/enum sanitization and one-click Reset to default.
- **Cached Voice Preview** ([tts-preview/route.js](web/app/api/tts-preview/route.js)): Calls Sarvam REST TTS (`https://api.sarvam.ai/text-to-speech`) server-side for 3 distinct voices (`priya`, `ritu`, `simran`) and caches MP3 buffers in memory to avoid repeating API spend.
- **Live Mid-Call Sync** ([agent/main.py](agent/main.py), [agent/prompts/aria.py](agent/prompts/aria.py), [CallPanel.jsx](web/components/CallPanel.jsx), [ControlPanel.jsx](web/components/ControlPanel.jsx)):
  - Loads saved Neon settings when a call connects.
  - Sends live updates over LiveKit data channel (`topic="aria.settings"`); Python applies `tts.update_options(pace=...)` and `aria_agent.update_instructions(...)` immediately for the next reply, while `Voice` and `Language` display honest `Applies from next call` badges.
  - Keeps Aura Skincare rules `NON-OVERRIDABLE` in the prompt (`Approve every refund` is ignored when conflicting with policy; empty box forbids inventing offers).

### Key Concepts
- **Mid-call vs Next-call settings:** `pace` and Gemini `instructions` can be mutated live on an active `AgentSession`, whereas changing Sarvam's pooled WebSocket speaker or STT language mode cleanly starts from the next call.
- **Security observation (4-digit verification trade-off):** Knowledge-based auth (`order_id + phone_last4`) prevents cross-order tampering when digits don't match, but anyone who knows both values could pass; real production adds SMS OTP + 3-attempt lockout.

---

## Stage 4: Live Transcripts, Structured Call Records & Error Handling (2026-12-29)

### What We Built & Why
- **Live Transcript & Latency Streaming** ([agent/main.py](agent/main.py), [LiveTranscript.jsx](web/components/LiveTranscript.jsx)): Streams each user and Aria utterance over LiveKit data channel (`aria.events`) with timestamps and per-reply latency (`EOU + LLM TTFT + TTS TTFB` in ms) while saving rows to Neon `transcripts` and `tool_logs`.
- **Structured Call Records** ([call_record_service.py](agent/services/call_record_service.py), [repository.py](agent/database/repository.py)): Allocates sequential `CALL-XXXX` IDs via Postgres `call_seq`. Python owns factual fields (`call_id`, `order_id`, `customer_verified`, `tools_used`, `handed_off_to_human`, `voice_settings`, `resolution_status`); Gemini classifies `customer_intent`, `customer_sentiment`, `language`, and `call_summary`, clamped to allowed enums with a deterministic heuristic fallback.
- **Call History Viewer & Error Banners** ([calls/route.js](web/app/api/calls/route.js), [calls/[callId]/route.js](web/app/api/calls/[callId]/route.js), [CallHistoryPanel.jsx](web/components/CallHistoryPanel.jsx), [CallPanel.jsx](web/components/CallPanel.jsx)): Lists past calls across page refreshes, displays the exact JSON record + transcript + tool logs, and surfaces distinct alerts for `MIC_BLOCKED`, `RATE_LIMIT` (`429`), and `PROVIDER_DOWN`.

### Key Concepts
- **Facts in code, semantics in LLM:** An LLM should never invent whether an order was verified or a tool succeeded; Python records ground-truth tool state, while Gemini extracts semantic fields validated by `validate_llm_classification()`.
- **Push vs. Poll:** Pushing transcript/latency events over LiveKit's WebRTC data channel avoids hammering Neon/Vercel with 1-second polling requests during active calls.

---

## Stage 5: Policy Gap Radar — Option E (2026-12-29)

### What We Built & Why
- **Cross-Language Gap Logging & Grouping** ([policy_gap_service.py](agent/services/policy_gap_service.py), [order_service.py](agent/services/order_service.py), [repository.py](agent/database/repository.py)): When `transfer_to_human` triggers with `reason="NOT_COVERED"`, Python logs `question`, `language`, `call_id`, `handoff_reason`, and `normalized_topic` to Neon `policy_gaps`.
- **Manager Radar Page & Draft Export** ([web/app/radar/page.jsx](web/app/radar/page.jsx), [web/app/api/policy-gaps/route.js](web/app/api/policy-gaps/route.js), [web/lib/policy-gaps.js](web/lib/policy-gaps.js)): Groups multilingual equivalents (e.g., `"Do you ship abroad?"` + `"Kya aap videsh mein shipping karte hain?"` → `international_shipping`, count `2`) showing count, languages, call IDs, handoff counts, and editable drafts with Copy + Export `.md`.

### Key Concepts
- **Human-in-the-loop safety:** Drafts live in `policy_gap_drafts` and are strictly isolated from `settings` and `build_aria_instructions()`, so unreviewed AI/manager drafts never leak into Aria's live answers automatically.
- **Deterministic cross-language normalization:** Keyword/slug rules map English, Hindi, and Hinglish phrasings to a single `topic_key` with zero extra LLM cost per logged gap.

---

## Stage 6: Security Hardening & Documentation (2026-12-29)

### What We Built & Why
- **Call & Abuse Guards** ([agent/main.py](agent/main.py), [order_service.py](agent/services/order_service.py), [rate-limit.js](web/lib/rate-limit.js), [token/route.js](web/app/api/token/route.js), [tts-preview/route.js](web/app/api/tts-preview/route.js), [orders/reset/route.js](web/app/api/orders/reset/route.js), [calls/[callId]/route.js](web/app/api/calls/%5BcallId%5D/route.js)):
  - Enforced `MAX_CALL_SECONDS = 300` in Python and `6m` JWT TTL in `/api/token`.
  - Added sliding-window IP rate limiting (`429`) on token creation, voice preview, and demo reset.
  - Added 5-attempt lookup lockout (`VERIFICATION_LOCKED`) per call and `^CALL-\d{4,}$` path validation.
- **Secret & Bundle Audit + README:** Verified `.env` is ignored and zero real keys appear across 72 Git-tracked files or `web/.next/static/`; documented setup, Mermaid architecture, Option E rationale, and limitations in [README.md](README.md).
- **Bug caught during live testing (`recoverable=True` false error banner):** LiveKit's `session.on("error")` fires even on transient, auto-retried `STTError`/`TTSError`/`LLMError` (`recoverable=True`) events, flashing a red `Provider Unavailable` banner even while Aria kept answering. Filtered non-rate-limit `recoverable=True` errors in `agent/main.py` and cleared transient banners on successful Aria turns.






