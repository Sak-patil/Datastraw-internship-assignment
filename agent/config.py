"""Configuration loader for Aria AI Voice Agent."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class AgentConfig:
    """Validated runtime settings loaded from environment variables."""

    livekit_url: str
    livekit_api_key: str
    livekit_api_secret: str
    deepgram_api_key: str
    google_api_key: str
    gemini_model: str
    sarvam_api_key: str
    sarvam_tts_model: str
    default_tts_speaker: str
    default_tts_language: str
    default_tts_pace: float
    database_url: str = ""


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def load_config() -> AgentConfig:
    """Load and validate Stage 0+ configuration from .env / environment."""
    tts_model = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3").strip() or "bulbul:v3"
    default_speaker = (
        "simran_enhi_customer" if tts_model == "bulbul:v4-flash" else "priya"
    )
    return AgentConfig(
        livekit_url=_require_env("LIVEKIT_URL"),
        livekit_api_key=_require_env("LIVEKIT_API_KEY"),
        livekit_api_secret=_require_env("LIVEKIT_API_SECRET"),
        deepgram_api_key=_require_env("DEEPGRAM_API_KEY"),
        google_api_key=_require_env("GOOGLE_API_KEY"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        or "gemini-3.5-flash-lite",
        sarvam_api_key=_require_env("SARVAM_API_KEY"),
        sarvam_tts_model=tts_model,
        default_tts_speaker=os.getenv("SARVAM_TTS_SPEAKER", default_speaker).strip()
        or default_speaker,
        default_tts_language=os.getenv("SARVAM_TTS_LANGUAGE", "hi-IN").strip()
        or "hi-IN",
        default_tts_pace=float(os.getenv("SARVAM_TTS_PACE", "1.0")),
        database_url=os.getenv("DATABASE_URL", "").strip(),
    )
