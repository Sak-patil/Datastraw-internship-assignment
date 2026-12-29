import { NextResponse } from "next/server";
import { resetDemoOrders } from "@/lib/db";
import { checkRateLimit } from "@/lib/rate-limit";

export async function POST(request) {
  const rl = checkRateLimit(request, { key: "orders-reset", limit: 15, windowMs: 60_000 });
  if (!rl.allowed) {
    return NextResponse.json(
      { error: "Too many reset requests. Please wait a minute." },
      { status: 429, headers: { "Retry-After": String(rl.retryAfterSec) } }
    );
  }

  try {
    const orders = await resetDemoOrders();
    return NextResponse.json({ ok: true, orders });
  } catch (err) {
    console.error("Failed to reset demo orders:", err);
    return NextResponse.json(
      { error: "Unable to reset demo orders." },
      { status: 500 }
    );
  }
}
