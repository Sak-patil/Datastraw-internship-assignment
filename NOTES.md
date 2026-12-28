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
