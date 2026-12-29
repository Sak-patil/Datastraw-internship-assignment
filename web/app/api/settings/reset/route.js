import { NextResponse } from "next/server";
import { resetSettings } from "@/lib/db";

export async function POST() {
  try {
    const settings = await resetSettings();
    return NextResponse.json({ ok: true, settings });
  } catch (err) {
    console.error("Failed to reset settings:", err);
    return NextResponse.json({ error: "Unable to reset settings." }, { status: 500 });
  }
}
