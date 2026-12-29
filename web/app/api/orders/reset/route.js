import { NextResponse } from "next/server";
import { resetDemoOrders } from "@/lib/db";

export async function POST() {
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
