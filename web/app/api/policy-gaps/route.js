import { NextResponse } from "next/server";
import { listPolicyGapsAndDrafts, savePolicyGapDraft } from "@/lib/db";
import { groupPolicyGaps } from "@/lib/policy-gaps";

export async function GET() {
  try {
    const { gapRows, draftsByTopic } = await listPolicyGapsAndDrafts();
    const groups = groupPolicyGaps(gapRows, draftsByTopic);
    return NextResponse.json({
      groups,
      total_gaps: gapRows.length,
    });
  } catch (err) {
    console.error("Failed to load policy gaps:", err);
    return NextResponse.json(
      { error: "Unable to load Policy Gap Radar data." },
      { status: 500 }
    );
  }
}

export async function PUT(request) {
  try {
    const body = await request.json();
    const topic_key = String(body?.topic_key || "").trim();
    const title = String(body?.title || topic_key).trim();
    const draft_text = String(body?.draft_text || "");

    if (!topic_key) {
      return NextResponse.json({ error: "Missing topic_key." }, { status: 400 });
    }

    // Drafts are stored strictly in policy_gap_drafts and NEVER touch Aria's settings.
    await savePolicyGapDraft({ topic_key, title, draft_text });
    return NextResponse.json({ ok: true, topic_key, draft_text });
  } catch (err) {
    console.error("Failed to save draft policy:", err);
    return NextResponse.json(
      { error: "Unable to save draft policy." },
      { status: 500 }
    );
  }
}
