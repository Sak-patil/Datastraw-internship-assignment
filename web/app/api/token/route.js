import crypto from "node:crypto";
import { NextResponse } from "next/server";
import { AccessToken } from "livekit-server-sdk";
import { getLiveKitConfig } from "@/lib/server-env";
import { checkRateLimit } from "@/lib/rate-limit";

export async function POST(request) {
  const rl = checkRateLimit(request, { key: "token", limit: 12, windowMs: 60_000 });
  if (!rl.allowed) {
    return NextResponse.json(
      { error: "Too many call requests. Please wait a minute before starting another call." },
      { status: 429, headers: { "Retry-After": String(rl.retryAfterSec) } }
    );
  }

  const { url, apiKey, apiSecret } = getLiveKitConfig();

  if (!url || !apiKey || !apiSecret) {
    return NextResponse.json(
      {
        error:
          "Server is missing LiveKit credentials (LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET).",
      },
      { status: 500 }
    );
  }

  try {
    const callSuffix = crypto.randomBytes(4).toString("hex");
    const roomName = `aria-call-${callSuffix}`;
    const identity = `caller-${crypto.randomBytes(3).toString("hex")}`;

    const token = new AccessToken(apiKey, apiSecret, {
      identity,
      name: "Aura Customer",
      ttl: "6m",
    });

    token.addGrant({
      roomJoin: true,
      room: roomName,
      canPublish: true,
      canSubscribe: true,
    });

    const jwt = await token.toJwt();

    return NextResponse.json({
      token: jwt,
      serverUrl: url,
      roomName,
      identity,
    });
  } catch (err) {
    console.error("Token generation failed:", err);
    return NextResponse.json(
      { error: "Failed to create LiveKit session token. Please try again." },
      { status: 500 }
    );
  }
}
