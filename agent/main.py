"""Stage 1 LiveKit voice agent for Aria (Aura Skincare).

Pipeline:
Silero VAD -> Deepgram Nova-3 (multi) -> Gemini 3.5 Flash-Lite -> Sarvam Bulbul v3
Includes interruption/noise tuning, one-time silence check-in before polite hangup,
and cold-start vs. per-turn reply latency logging.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time

from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    JobProcess,
    MetricsCollectedEvent,
    UserStateChangedEvent,
    WorkerOptions,
    cli,
    metrics,
)
from livekit.agents.metrics import EOUMetrics, LLMMetrics, TTSMetrics
from livekit.plugins import deepgram, google, sarvam, silero

from agent.config import load_config
from agent.prompts.aria import build_aria_instructions

PROCESS_START_TIME = time.perf_counter()
SILENCE_CHECKIN_SECONDS = 12.0
SILENCE_HANGUP_SECONDS = 12.0

logger = logging.getLogger("aria.agent")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


class AriaAgent(Agent):
    """Aria voice support agent for Aura Skincare."""

    def __init__(self) -> None:
        super().__init__(instructions=build_aria_instructions())

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=(
                "Greet the caller warmly in one short sentence as Aria from Aura Skincare, "
                "and ask how you can help today."
            )
        )


def prewarm(proc: JobProcess) -> None:
    """Preload Silero VAD once per worker process to reduce per-call cold start."""
    t0 = time.perf_counter()
    proc.userdata["vad"] = silero.VAD.load(
        activation_threshold=0.55,
        min_speech_duration=0.08,
        min_silence_duration=0.50,
    )
    logger.info("Prewarmed Silero VAD in %.0f ms", (time.perf_counter() - t0) * 1000)


async def entrypoint(ctx: JobContext) -> None:
    """Connect to LiveKit room and manage the Aria conversation lifecycle."""
    entry_t0 = time.perf_counter()
    cfg = load_config()

    vad = ctx.proc.userdata.get("vad") or silero.VAD.load(
        activation_threshold=0.55,
        min_speech_duration=0.08,
        min_silence_duration=0.50,
    )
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
        turn_handling={
            "turn_detection": "vad",
            "endpointing": {
                "mode": "fixed",
                "min_delay": 0.35,
                "max_delay": 0.85,
            },
            "interruption": {
                "enabled": True,
                "mode": "vad",
                "min_duration": 0.50,
                "min_words": 1,
                "false_interruption_timeout": 1.5,
                "resume_false_interruption": True,
            },
        },
        user_away_timeout=SILENCE_CHECKIN_SECONDS,
    )

    turn_timings: dict[str, float] = {}
    silence_state: dict[str, object] = {
        "checked_in": False,
        "hangup_task": None,
        "last_user_text": "",
    }

    def cancel_hangup_timer() -> None:
        task = silence_state.get("hangup_task")
        if isinstance(task, asyncio.Task) and not task.done():
            task.cancel()
        silence_state["hangup_task"] = None

    async def hangup_after_second_silence(checkin_handle: object) -> None:
        try:
            wait_playout = getattr(checkin_handle, "wait_for_playout", None)
            if callable(wait_playout):
                await wait_playout()
            await asyncio.sleep(SILENCE_HANGUP_SECONDS)
            logger.info("Caller stayed silent after check-in; ending call politely.")
            handle = session.generate_reply(
                instructions=(
                    "The caller is still silent after your check-in. Say a brief, polite "
                    "goodbye as Aria from Aura Skincare and let them know they can call back anytime."
                ),
                allow_interruptions=False,
            )
            await handle.wait_for_playout()
            ctx.shutdown(reason="caller_inactive")
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.warning("Error during silence hangup: %s", exc)

    @session.on("user_state_changed")
    def _on_user_state_changed(ev: UserStateChangedEvent) -> None:
        if ev.new_state == "speaking":
            silence_state["checked_in"] = False
            cancel_hangup_timer()
            return

        if ev.new_state == "away" and not silence_state["checked_in"]:
            silence_state["checked_in"] = True
            logger.info("Caller silent for %.0fs; checking in once.", SILENCE_CHECKIN_SECONDS)
            checkin_handle = session.generate_reply(
                instructions=(
                    "The caller has gone quiet. Check in warmly once in one short sentence "
                    "(matching the language they used earlier) asking if they are still there."
                )
            )
            cancel_hangup_timer()
            silence_state["hangup_task"] = asyncio.create_task(
                hangup_after_second_silence(checkin_handle)
            )

    @session.on("user_input_transcribed")
    def _on_user_transcript(ev: object) -> None:
        transcript = getattr(ev, "transcript", "")
        is_final = getattr(ev, "is_final", False)
        if is_final and transcript:
            silence_state["checked_in"] = False
            silence_state["last_user_text"] = transcript
            cancel_hangup_timer()
            logger.info("USER (final): %s", transcript)

    @session.on("agent_false_interruption")
    def _on_false_interruption(ev: object) -> None:
        logger.info("Ignored brief noise/cough (false interruption resumed=%s)", getattr(ev, "resumed", None))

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

    @session.on("close")
    def _on_close(ev: object) -> None:
        cancel_hangup_timer()
        logger.info("Session closed (reason=%s)", getattr(ev, "reason", "unknown"))

    await ctx.connect()
    with contextlib.suppress(Exception):
        await ctx.wait_for_participant()
    await session.start(room=ctx.room, agent=AriaAgent())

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
