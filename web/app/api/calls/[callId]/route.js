import { NextResponse } from "next/server";
import { getCallDetail } from "@/lib/db";

export async function GET(_request, context) {
  try {
    const { callId } = await context.params;
    const detail = await getCallDetail(callId);
    if (!detail) {
      return NextResponse.json({ error: "Call not found." }, { status: 404 });
    }
    return NextResponse.json(detail);
  } catch (err) {
    console.error("Failed to fetch call detail:", err);
    return NextResponse.json(
      { error: "Unable to load call record." },
      { status: 500 }
    );
  }
}
