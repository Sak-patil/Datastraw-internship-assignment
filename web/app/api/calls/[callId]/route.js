import { NextResponse } from "next/server";
import { getCallDetail } from "@/lib/db";

const CALL_ID_RE = /^CALL-\d{4,}$/;

export async function GET(_request, context) {
  try {
    const { callId } = await context.params;
    const cleanId = String(callId || "").trim().toUpperCase();
    if (!CALL_ID_RE.test(cleanId)) {
      return NextResponse.json({ error: "Invalid call ID format." }, { status: 400 });
    }

    const detail = await getCallDetail(cleanId);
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
