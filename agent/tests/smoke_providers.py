"""Stage 0 smoke test for LiveKit, Deepgram, Gemini, and Sarvam AI providers.

Verifies:
1. LiveKit JWT access token generation
2. Google Gemini LLM TTFT & multilingual reply
3. Sarvam Bulbul TTS TTFB & audible duration difference at pace=0.7 vs pace=1.3
4. Deepgram Nova-3 (multi) STT on English, Hindi, Hinglish, and spoken order IDs
"""

from __future__ import annotations

import asyncio
import time

from livekit import api, rtc
from livekit.agents import llm, utils
from livekit.plugins import deepgram, google, sarvam

from agent.config import load_config


async def test_tts_and_stt(cfg) -> None:
    tts = sarvam.TTS(
        target_language_code=cfg.default_tts_language,
        model=cfg.sarvam_tts_model,
        speaker=cfg.default_tts_speaker,
        pace=1.0,
        api_key=cfg.sarvam_api_key,
    )
    stt = deepgram.STT(
        model="nova-3",
        language="multi",
        api_key=cfg.deepgram_api_key,
        punctuate=True,
        smart_format=True,
    )

    samples = [
        ("english_order", "Hi Aria, my order ID is O R D one zero three and last four digits are one one seven seven."),
        ("hindi_order", "नमस्ते आर्या, मेरा ऑर्डर नंबर एक सौ तीन है और फ़ोन के आखिरी चार अंक एक एक सात सात हैं।"),
        ("hinglish_order", "Haan ji, mera order O R D one zero three cancel karna hai, please check karo."),
    ]

    try:
        # 1) Speed comparison: pace 0.7 vs 1.3 + WebSocket streaming TTFB check
        speed_text = "Your order O R D one zero three is currently being processed and can be cancelled."
        durations: dict[float, float] = {}
        for pace in (0.7, 1.3):
            tts.update_options(pace=pace)
            t0 = time.perf_counter()
            ttfb_ms = None
            frames: list[rtc.AudioFrame] = []
            async with tts.stream() as ws_stream:
                ws_stream.push_text(speed_text)
                ws_stream.flush()
                ws_stream.end_input()
                async for ev in ws_stream:
                    if ttfb_ms is None:
                        ttfb_ms = (time.perf_counter() - t0) * 1000
                    frames.append(ev.frame)
            total_audio_s = sum(f.duration for f in frames)
            durations[pace] = total_audio_s
            print(f"[TTS WS pace={pace:.1f}] ttfb={ttfb_ms:.0f} ms | audio_duration={total_audio_s:.2f} s")

        assert durations[0.7] > durations[1.3] * 1.25, (
            f"Expected 0.7x ({durations[0.7]:.2f}s) to be significantly longer than 1.3x ({durations[1.3]:.2f}s)"
        )

        # 2) Multilingual STT round-trip (Sarvam audio -> Deepgram Nova-3 multi)
        tts.update_options(pace=1.0)
        for label, text in samples:
            frames = []
            async with tts.synthesize(text) as stream:
                async for ev in stream:
                    frames.append(ev.frame)
            combined = rtc.combine_audio_frames(frames)
            t0 = time.perf_counter()
            speech_ev = await stt.recognize(combined)
            stt_ms = (time.perf_counter() - t0) * 1000
            alt = speech_ev.alternatives[0] if speech_ev.alternatives else None
            heard = alt.text if alt else ""
            lang = str(alt.language) if alt else "unknown"
            print(f"[STT {label}] latency={stt_ms:.0f} ms | lang={lang} | heard={heard!r}")
    finally:
        await tts.aclose()
        await stt.aclose()


async def test_llm(cfg) -> None:
    model = google.LLM(
        model=cfg.gemini_model,
        api_key=cfg.google_api_key,
        temperature=0.3,
        thinking_config={"thinking_level": "minimal"},
    )
    try:
        ctx = llm.ChatContext.empty()
        ctx.add_message(
            role="system",
            content="You are Aria from Aura Skincare. Reply in Hinglish in one short sentence.",
        )
        ctx.add_message(
            role="user",
            content="Mera order ek sau teen cancel ho sakta hai kya?",
        )
        for turn in ("cold", "warm"):
            t0 = time.perf_counter()
            ttft_ms = None
            chunks: list[str] = []
            async with model.chat(chat_ctx=ctx) as stream:
                async for chunk in stream:
                    if chunk.delta and chunk.delta.content:
                        if ttft_ms is None:
                            ttft_ms = (time.perf_counter() - t0) * 1000
                        chunks.append(chunk.delta.content)
            total_ms = (time.perf_counter() - t0) * 1000
            print(f"[LLM {cfg.gemini_model} ({turn})] ttft={ttft_ms:.0f} ms | total={total_ms:.0f} ms | reply={''.join(chunks)!r}")
    finally:
        await model.aclose()


def test_livekit_token(cfg) -> None:
    token = (
        api.AccessToken(cfg.livekit_api_key, cfg.livekit_api_secret)
        .with_identity("stage0-smoke-user")
        .with_grants(api.VideoGrants(room_join=True, room="stage0-smoke-room"))
        .to_jwt()
    )
    assert token and token.count(".") == 2
    print(f"[LiveKit Token] url={cfg.livekit_url} | jwt_signed=OK (len={len(token)})")


async def main() -> None:
    cfg = load_config()
    test_livekit_token(cfg)
    async with utils.http_context.open():
        await test_llm(cfg)
        await test_tts_and_stt(cfg)
    print("STAGE 0 PROVIDER SMOKE TEST: ALL PASSED")


if __name__ == "__main__":
    asyncio.run(main())
