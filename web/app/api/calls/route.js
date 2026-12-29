import { NextResponse } from "next/server";
import { listCalls } from "@/lib/db";

export async function GET() {
  try {
    const calls = await listCalls(40);
    return NextResponse.json({ calls });
  } catch (err) {
    console.error("Failed to list calls:", err);
    return NextResponse.json(
      { error: "Unable to load call history." },
      { status: 500 }
    );
  }
}
