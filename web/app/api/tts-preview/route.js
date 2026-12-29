import { NextResponse } from "next/server";
import { ensureServerEnv } from "@/lib/server-env";
import { checkRateLimit } from "@/lib/rate-limit";

const ALLOWED_VOICES = {
  priya: { label: "Priya (Warm & Clear)", lang: "en-IN" },
  ritu: { label: "Ritu (Crisp & Professional)", lang: "en-IN" },
  simran: { label: "Simran (Soft & Calm)", lang: "en-IN" },
};

const PREVIEW_TEXT =
  "Hi, I am Aria from Aura Skincare. How can I help with your order today?";

// In-memory cache so repeated preview clicks cost zero extra Sarvam credits
const previewCache = new Map();

export async function POST(request) {
  const rl = checkRateLimit(request, { key: "tts-preview", limit: 20, windowMs: 60_000 });
  if (!rl.allowed) {
    return NextResponse.json(
      { error: "Too many voice preview requests. Please wait a minute." },
      { status: 429, headers: { "Retry-After": String(rl.retryAfterSec) } }
    );
  }

  ensureServerEnv();
  const apiKey = (process.env.SARVAM_API_KEY || "").trim();
  const model = (process.env.SARVAM_TTS_MODEL || "bulbul:v3").trim() || "bulbul:v3";

  if (!apiKey) {
    return NextResponse.json(
      { error: "Server is missing SARVAM_API_KEY." },
      { status: 500 }
    );
  }

  let body = {};
  try {
    body = await request.json();
  } catch {
    body = {};
  }

  const rawVoice = String(body.voice || "priya").toLowerCase().trim();
  const voice = ALLOWED_VOICES[rawVoice] ? rawVoice : "priya";
  const rawSpeed = Number(body.speed ?? 1.0);
  const pace = Number.isFinite(rawSpeed)
    ? Math.round(Math.max(0.7, Math.min(1.3, rawSpeed)) * 100) / 100
    : 1.0;

  const cacheKey = `${model}:${voice}:${pace}`;
  if (previewCache.has(cacheKey)) {
    const cachedBuffer = previewCache.get(cacheKey);
    return new NextResponse(cachedBuffer, {
      status: 200,
      headers: {
        "Content-Type": "audio/mpeg",
        "Cache-Control": "private, max-age=3600",
      },
    });
  }

  try {
    const res = await fetch("https://api.sarvam.ai/text-to-speech", {
      method: "POST",
      headers: {
        "api-subscription-key": apiKey,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        target_language_code: "hi-IN",
        text: PREVIEW_TEXT,
        speaker: voice,
        pace,
        speech_sample_rate: 22050,
        model,
        output_audio_codec: "mp3",
      }),
    });

    if (!res.ok) {
      const detail = await res.text();
      console.error("Sarvam preview error:", res.status, detail);
      return NextResponse.json(
        { error: "Voice preview provider is currently unavailable." },
        { status: 502 }
      );
    }

    const data = await res.json();
    const b64 = data?.audios?.[0];
    if (!b64) {
      return NextResponse.json(
        { error: "Voice preview returned empty audio." },
        { status: 502 }
      );
    }

    const audioBuffer = Buffer.from(b64, "base64");
    if (previewCache.size > 30) {
      previewCache.clear();
    }
    previewCache.set(cacheKey, audioBuffer);

    return new NextResponse(audioBuffer, {
      status: 200,
      headers: {
        "Content-Type": "audio/mpeg",
        "Cache-Control": "private, max-age=3600",
      },
    });
  } catch (err) {
    console.error("Sarvam preview failed:", err);
    return NextResponse.json(
      { error: "Could not reach voice preview provider." },
      { status: 502 }
    );
  }
}
