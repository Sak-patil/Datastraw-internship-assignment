import { NextResponse } from "next/server";
import { listOrders } from "@/lib/db";

export async function GET() {
  try {
    const orders = await listOrders();
    return NextResponse.json({ orders });
  } catch (err) {
    console.error("Failed to list orders:", err);
    return NextResponse.json(
      { error: "Unable to load demo orders from database." },
      { status: 500 }
    );
  }
}
