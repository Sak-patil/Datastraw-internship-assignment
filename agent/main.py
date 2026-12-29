"""Stage 3 LiveKit voice agent for Aria (Aura Skincare).

Pipeline:
Silero VAD -> Deepgram Nova-3 (multi) -> Gemini 3.5 Flash-Lite -> Sarvam Bulbul v3
Loads saved Neon settings at call start and applies speed/tone/length/custom
instructions live mid-call over the LiveKit data channel (`aria.settings`).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
import uuid
from typing import Any, Awaitable, Callable

from livekit import rtc
from livekit.agents import (
    Agent,
    AgentSession,
    ConversationItemAddedEvent,
    JobContext,
    JobProcess,
    MetricsCollectedEvent,
    RunContext,
    UserStateChangedEvent,
    WorkerOptions,
    cli,
    function_tool,
    metrics,
)
from livekit.agents.metrics import EOUMetrics, LLMMetrics, TTSMetrics
from livekit.plugins import deepgram, google, sarvam, silero

from agent.config import load_config
from agent.database.repository import (
    DEFAULT_SETTINGS,
    InMemoryOrderRepository,
    OrderRepository,
    PostgresOrderRepository,
)
from agent.prompts.aria import build_aria_instructions
from agent.services.order_service import CallSessionState, OrderToolService

PROCESS_START_TIME = time.perf_counter()
SILENCE_CHECKIN_SECONDS = 12.0
SILENCE_HANGUP_SECONDS = 12.0
ALLOWED_VOICES = {"priya", "ritu", "simran"}

logger = logging.getLogger("aria.agent")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


class AriaAgent(Agent):
    """Aria voice support agent with Python-enforced order & handoff tools."""

    def __init__(
        self,
        tool_service: OrderToolService,
        publish_event: Callable[[dict[str, Any]], Awaitable[None]],
        initial_settings: dict[str, Any] | None = None,
    ) -> None:
        cfg = initial_settings or DEFAULT_SETTINGS
        super().__init__(
            instructions=build_aria_instructions(
                str(cfg.get("custom_instructions", "")),
                tone=str(cfg.get("tone", "Friendly")),
                reply_length=str(cfg.get("reply_length", "Short")),
                language=str(cfg.get("language", "Auto")),
            )
        )
        self._tool_service = tool_service
        self._publish_event = publish_event

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=(
                "Greet the caller warmly in one short sentence as Aria from Aura Skincare "
                "matching your active tone and language setting, and ask how you can help today."
            )
        )

    @function_tool
    async def get_order_details(
        self, context: RunContext, order_id: str, phone_last4: str
    ) -> dict[str, Any]:
        """Look up an Aura Skincare order after verifying both order ID and last 4 phone digits."""
        result = await asyncio.to_thread(
            self._tool_service.get_order_details, order_id, phone_last4
        )
        logger.info("TOOL get_order_details(%r) -> verified=%s", order_id, result.get("verified"))
        await self._publish_event(
            {
                "type": "tool_called",
                "tool": "get_order_details",
                "ok": bool(result.get("ok")),
                "verified": bool(result.get("verified")),
            }
        )
        return result

    @function_tool
    async def cancel_order(self, context: RunContext, order_id: str) -> dict[str, Any]:
        """Cancel a Processing order. First call requests confirmation; cancels only on a later clear yes."""
        result = await asyncio.to_thread(self._tool_service.cancel_order, order_id)
        logger.info(
            "TOOL cancel_order(%r) -> cancelled=%s needs_confirmation=%s",
            order_id,
            result.get("cancelled"),
            result.get("needs_confirmation", False),
        )
        await self._publish_event(
            {
                "type": "tool_called",
                "tool": "cancel_order",
                "ok": bool(result.get("ok")),
                "cancelled": bool(result.get("cancelled")),
            }
        )
        if result.get("cancelled"):
            await self._publish_event(
                {
                    "type": "order_updated",
                    "order_id": result.get("order_id"),
                    "status": result.get("status", "Cancelled"),
                }
            )
        return result

    @function_tool
    async def transfer_to_human(
        self, context: RunContext, reason: str, summary: str
    ) -> dict[str, Any]:
        """Transfer caller to a simulated human specialist for damaged products, human requests, or uncovered policies."""
        result = await asyncio.to_thread(
            self._tool_service.transfer_to_human, reason, summary
        )
        handoff = result.get("handoff")
        logger.info("TOOL transfer_to_human -> %s", handoff)
        if handoff:
            await self._publish_event({"type": "human_handoff", "handoff": handoff})
        return result


def prewarm(proc: JobProcess) -> None:
    """Preload Silero VAD once per worker process to reduce per-call cold start."""
    t0 = time.perf_counter()
    proc.userdata["vad"] = silero.VAD.load(
        activation_threshold=0.55,
        min_speech_duration=0.08,
        min_silence_duration=0.50,
    )
    logger.info("Prewarmed Silero VAD in %.0f ms", (time.perf_counter() - t0) * 1000)


def _create_repository(database_url: str) -> OrderRepository:
    if database_url:
        repo = PostgresOrderRepository(database_url)
        repo.ensure_schema_and_seed()
        return repo
    logger.warning("DATABASE_URL not set; falling back to InMemoryOrderRepository.")
    return InMemoryOrderRepository()


def _load_initial_state(database_url: str) -> tuple[OrderRepository, dict[str, Any]]:
    repo = _create_repository(database_url)
    settings = repo.get_settings()
    return repo, settings


async def entrypoint(ctx: JobContext) -> None:
    """Connect to LiveKit room and manage the Aria conversation lifecycle."""
    entry_t0 = time.perf_counter()
    cfg = load_config()
    repo, active_settings = await asyncio.to_thread(_load_initial_state, cfg.database_url)

    call_id = f"CALL-{uuid.uuid4().hex[:6].upper()}"
    state = CallSessionState(call_id=call_id)
    tool_service = OrderToolService(repo=repo, state=state)

    async def publish_event(payload: dict[str, Any]) -> None:
        try:
            lp = ctx.room.local_participant
            if lp is not None:
                await lp.publish_data(
                    json.dumps(payload),
                    reliable=True,
                    topic="aria.events",
                )
        except Exception as exc:
            logger.warning("Failed to publish UI event: %s", exc)

    initial_speed = max(0.7, min(1.3, float(active_settings.get("speed", cfg.default_tts_pace))))
    raw_voice = str(active_settings.get("voice", cfg.default_tts_speaker)).lower()
    initial_voice = raw_voice if raw_voice in ALLOWED_VOICES else cfg.default_tts_speaker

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
        speaker=initial_voice,
        pace=initial_speed,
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

    aria_agent = AriaAgent(
        tool_service=tool_service,
        publish_event=publish_event,
        initial_settings=active_settings,
    )

    turn_timings: dict[str, float] = {}
    silence_state: dict[str, object] = {
        "checked_in": False,
        "hangup_task": None,
    }

    async def apply_live_settings(update: dict[str, Any]) -> None:
        if "speed" in update:
            try:
                new_speed = max(0.7, min(1.3, float(update["speed"])))
                active_settings["speed"] = new_speed
                tts.update_options(pace=new_speed)
                logger.info("LIVE SETTING | speed=%.2fx", new_speed)
            except (TypeError, ValueError):
                pass

        prompt_changed = False
        for key in ("tone", "reply_length", "custom_instructions"):
            if key in update:
                active_settings[key] = update[key]
                prompt_changed = True

        if prompt_changed:
            new_instructions = build_aria_instructions(
                str(active_settings.get("custom_instructions", "")),
                tone=str(active_settings.get("tone", "Friendly")),
                reply_length=str(active_settings.get("reply_length", "Short")),
                language=str(active_settings.get("language", "Auto")),
            )
            await aria_agent.update_instructions(new_instructions)
            logger.info(
                "LIVE SETTING | tone=%s length=%s custom_len=%d",
                active_settings.get("tone"),
                active_settings.get("reply_length"),
                len(str(active_settings.get("custom_instructions", ""))),
            )

        await publish_event(
            {
                "type": "settings_applied",
                "speed": active_settings.get("speed"),
                "tone": active_settings.get("tone"),
            }
        )

    @ctx.room.on("data_received")
    def _on_data_received(packet: rtc.DataPacket) -> None:
        if packet.topic != "aria.settings":
            return
        try:
            payload = json.loads(packet.data.decode("utf-8"))
            if isinstance(payload, dict):
                asyncio.create_task(apply_live_settings(payload))
        except Exception as exc:
            logger.warning("Invalid aria.settings packet: %s", exc)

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

    @session.on("conversation_item_added")
    def _on_conversation_item(ev: ConversationItemAddedEvent) -> None:
        item = ev.item
        role = getattr(item, "role", None)
        raw_text = getattr(item, "text_content", None)
        text = raw_text() if callable(raw_text) else (raw_text or "")
        if role == "user" and text:
            state.record_user_turn(text)
            silence_state["checked_in"] = False
            cancel_hangup_timer()
            logger.info("USER TURN #%d: %s", state.user_turn_count, text)

    @session.on("user_input_transcribed")
    def _on_user_transcript(ev: object) -> None:
        transcript = getattr(ev, "transcript", "")
        is_final = getattr(ev, "is_final", False)
        if is_final and transcript:
            silence_state["checked_in"] = False
            cancel_hangup_timer()
            logger.info("USER (final): %s", transcript)

    @session.on("agent_false_interruption")
    def _on_false_interruption(ev: object) -> None:
        logger.info(
            "Ignored brief noise/cough (false interruption resumed=%s)",
            getattr(ev, "resumed", None),
        )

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
    await session.start(room=ctx.room, agent=aria_agent)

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
