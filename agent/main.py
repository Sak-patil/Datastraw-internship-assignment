"""Stage 0 minimal LiveKit voice agent for Aria (Aura Skincare).

Tests the end-to-end voice pipeline:
Silero VAD -> Deepgram Nova-3 (multi) -> Gemini Flash-Lite -> Sarvam Bulbul TTS
and logs cold-start delay vs. per-turn reply latency.
"""

from __future__ import annotations

import logging
import time

from livekit import agents
from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    JobProcess,
    MetricsCollectedEvent,
    RunContext,
    WorkerOptions,
    cli,
    function_tool,
    metrics,
)
from livekit.agents.metrics import EOUMetrics, LLMMetrics, STTMetrics, TTSMetrics
from livekit.plugins import deepgram, google, sarvam, silero

from agent.config import load_config

PROCESS_START_TIME = time.perf_counter()
logger = logging.getLogger("aria.agent")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")


class Stage0AriaAgent(Agent):
    """Minimal Aria voice agent for Stage 0 pipeline & speed verification."""

    def __init__(self) -> None:
        super().__init__(
            instructions=(
                "You are Aria, a warm, brief voice support assistant for Aura Skincare. "
                "Understand English, Hindi, and Hinglish, and reply in the exact language "
                "the caller uses. Keep replies to 1-2 short natural sentences. "
                "If the caller asks you to change speaking speed (for example 0.7 or 1.3), "
                "call set_speech_speed with the requested pace."
            )
        )

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=(
                "Greet the caller warmly in one short sentence as Aria from Aura Skincare, "
                "and ask how you can help today."
            )
        )

    @function_tool
    async def set_speech_speed(self, context: RunContext, pace: float) -> str:
        """Adjust Aria's speaking speed live between 0.7 and 1.3."""
        clamped = max(0.7, min(1.3, float(pace)))
        if self.session.tts is not None and hasattr(self.session.tts, "update_options"):
            self.session.tts.update_options(pace=clamped)
            logger.info("Updated TTS pace live to %.2fx", clamped)
            return f"Speech speed updated to {clamped:.2f}x for this and following replies."
        return "Live speed update is not supported by the active TTS provider."


def prewarm(proc: JobProcess) -> None:
    """Preload Silero VAD once per worker process to keep call cold-start low."""
    t0 = time.perf_counter()
    proc.userdata["vad"] = silero.VAD.load()
    logger.info("Prewarmed Silero VAD in %.0f ms", (time.perf_counter() - t0) * 1000)


async def entrypoint(ctx: JobContext) -> None:
    """Connect to LiveKit room and start the Stage 0 STT -> LLM -> TTS session."""
    entry_t0 = time.perf_counter()
    cfg = load_config()

    vad = ctx.proc.userdata.get("vad") or silero.VAD.load()
    stt = deepgram.STT(
        model="nova-3",
        language="multi",
        api_key=cfg.deepgram_api_key,
        interim_results=True,
        punctuate=True,
        smart_format=True,
    )
    llm = google.LLM(
        model=cfg.gemini_model,
        api_key=cfg.google_api_key,
        temperature=0.4,
        thinking_config={"thinking_level": "minimal"},
    )
    tts = sarvam.TTS(
        target_language_code=cfg.default_tts_language,
        model=cfg.sarvam_tts_model,
        speaker=cfg.default_tts_speaker,
        pace=cfg.default_tts_pace,
        api_key=cfg.sarvam_api_key,
    )

    session = AgentSession(
        vad=vad,
        stt=stt,
        llm=llm,
        tts=tts,
        min_endpointing_delay=0.45,
        max_endpointing_delay=2.5,
    )

    turn_timings: dict[str, float] = {}

    @session.on("metrics_collected")
    def _on_metrics_collected(ev: MetricsCollectedEvent) -> None:
        m = ev.metrics
        metrics.log_metrics(m)
        if isinstance(m, EOUMetrics):
            turn_timings["eou_ms"] = m.end_of_utterance_delay * 1000
        elif isinstance(m, LLMMetrics):
            turn_timings["llm_ttft_ms"] = m.ttft * 1000
        elif isinstance(m, TTSMetrics):
            turn_timings["tts_ttfb_ms"] = m.ttfb * 1000
            total_ms = (
                turn_timings.get("eou_ms", 0.0)
                + turn_timings.get("llm_ttft_ms", 0.0)
                + turn_timings.get("tts_ttfb_ms", 0.0)
            )
            logger.info(
                "REPLY LATENCY | total=%.0f ms (eou=%.0f ms + llm_ttft=%.0f ms + tts_ttfb=%.0f ms)",
                total_ms,
                turn_timings.get("eou_ms", 0.0),
                turn_timings.get("llm_ttft_ms", 0.0),
                turn_timings.get("tts_ttfb_ms", 0.0),
            )

    @session.on("user_input_transcribed")
    def _on_user_transcript(ev: object) -> None:
        transcript = getattr(ev, "transcript", "")
        is_final = getattr(ev, "is_final", False)
        if is_final and transcript:
            logger.info("USER (final): %s", transcript)

    await ctx.connect()
    await session.start(room=ctx.room, agent=Stage0AriaAgent())

    cold_start_ms = (time.perf_counter() - entry_t0) * 1000
    since_proc_ms = (time.perf_counter() - PROCESS_START_TIME) * 1000
    logger.info(
        "COLD START | entrypoint_ready=%.0f ms | process_to_ready=%.0f ms",
        cold_start_ms,
        since_proc_ms,
    )


if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            prewarm_fnc=prewarm,
        )
    )
