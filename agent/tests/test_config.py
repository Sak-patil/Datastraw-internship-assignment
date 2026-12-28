"""Unit tests for Stage 0 configuration loading (offline, no API calls)."""

from __future__ import annotations

from agent.config import load_config


def test_load_config_reads_env_and_defaults(monkeypatch) -> None:
    monkeypatch.setenv("LIVEKIT_URL", "wss://example.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "lk_key")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "lk_secret")
    monkeypatch.setenv("DEEPGRAM_API_KEY", "dg_key")
    monkeypatch.setenv("GOOGLE_API_KEY", "g_key")
    monkeypatch.setenv("SARVAM_API_KEY", "s_key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setenv("SARVAM_TTS_MODEL", "bulbul:v3")

    cfg = load_config()
    assert cfg.gemini_model == "gemini-3.5-flash-lite"
    assert cfg.sarvam_tts_model == "bulbul:v3"
    assert cfg.default_tts_speaker == "priya"
    assert cfg.default_tts_pace == 1.0
