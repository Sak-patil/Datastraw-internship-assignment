"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Check,
  Copy,
  Download,
  PhoneCall,
  Radar,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";

export default function PolicyGapRadarPage() {
  const [groups, setGroups] = useState([]);
  const [totalGaps, setTotalGaps] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [draftEdits, setDraftEdits] = useState({});
  const [savingKey, setSavingKey] = useState("");
  const [savedNotice, setSavedNotice] = useState("");
  const [copiedKey, setCopiedKey] = useState("");

  const fetchGaps = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetch("/api/policy-gaps", { cache: "no-store" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to load Policy Gap Radar");
      setGroups(data.groups || []);
      setTotalGaps(data.total_gaps || 0);
    } catch (err) {
      setError(err?.message || "Could not load Policy Gap Radar.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchGaps();
  }, [fetchGaps]);

  const handleSaveDraft = async (group) => {
    const text =
      draftEdits[group.topic_key] !== undefined
        ? draftEdits[group.topic_key]
        : group.draft_policy;

    setSavingKey(group.topic_key);
    setSavedNotice("");
    setError("");
    try {
      const res = await fetch("/api/policy-gaps", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic_key: group.topic_key,
          title: group.title,
          draft_text: text,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to save draft");
      setGroups((prev) =>
        prev.map((g) =>
          g.topic_key === group.topic_key ? { ...g, draft_policy: text } : g
        )
      );
      setSavedNotice(`Saved draft for "${group.title}" (not auto-applied to Aria).`);
    } catch (err) {
      setError(err?.message || "Could not save draft.");
    } finally {
      setSavingKey("");
    }
  };

  const handleCopyDraft = async (group) => {
    const text =
      draftEdits[group.topic_key] !== undefined
        ? draftEdits[group.topic_key]
        : group.draft_policy;
    await navigator.clipboard.writeText(text);
    setCopiedKey(group.topic_key);
    setTimeout(() => setCopiedKey(""), 1800);
  };

  const handleExportMarkdown = () => {
    const lines = [
      "# Aura Skincare — Policy Gap Radar Drafts",
      "",
      "> Generated for support manager review. Drafts are NEVER auto-applied to Aria.",
      "",
    ];
    for (const g of groups) {
      const text =
        draftEdits[g.topic_key] !== undefined ? draftEdits[g.topic_key] : g.draft_policy;
      lines.push(`## ${g.title} (${g.count} occurrence${g.count === 1 ? "" : "s"})`);
      lines.push(`- **Languages:** ${g.languages.join(", ")}`);
      lines.push(`- **Call IDs:** ${g.call_ids.join(", ") || "N/A"}`);
      lines.push(`- **Handoffs:** ${g.handoff_count}`);
      lines.push(`- **Draft Policy:** ${text}`);
      lines.push("");
    }

    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "aura-policy-gap-drafts.md";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <main className="mx-auto flex min-h-screen max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-rose-700">
            Aura Skincare
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-stone-900">
            Policy Gap Radar
          </h1>
        </div>
        <nav className="flex items-center gap-2 rounded-2xl border border-stone-200 bg-white p-1">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold text-stone-600 hover:bg-stone-100"
          >
            <PhoneCall className="h-3.5 w-3.5" />
            Voice Support
          </Link>
          <Link
            href="/radar"
            className="inline-flex items-center gap-1.5 rounded-xl bg-stone-900 px-3.5 py-1.5 text-xs font-semibold text-white"
          >
            <Radar className="h-3.5 w-3.5" />
            Policy Gap Radar
          </Link>
        </nav>
      </header>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
        <div className="flex items-start gap-2.5">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <p>
            <strong>Human-in-the-loop guardrail:</strong> Unanswered customer questions are grouped across English, Hindi, and Hinglish here. Drafts <strong>NEVER</strong> become Aria&apos;s knowledge automatically—review, edit, and export before configuring them in Voice Control Panel.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={fetchGaps}
            disabled={loading}
            className="inline-flex items-center gap-1 rounded-xl border border-amber-300 bg-white px-3 py-1.5 font-semibold text-stone-800 hover:bg-amber-100/60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <button
            type="button"
            onClick={handleExportMarkdown}
            disabled={groups.length === 0}
            className="inline-flex items-center gap-1.5 rounded-xl bg-stone-900 px-3 py-1.5 font-semibold text-white hover:bg-stone-800 disabled:opacity-40"
          >
            <Download className="h-3.5 w-3.5" />
            Export .md
          </button>
        </div>
      </div>

      {error && (
        <p className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700">
          {error}
        </p>
      )}
      {savedNotice && (
        <p className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-800">
          {savedNotice}
        </p>
      )}

      <div className="text-xs text-stone-500">
        Showing <strong>{groups.length}</strong> grouped topic{groups.length === 1 ? "" : "s"} from{" "}
        <strong>{totalGaps}</strong> uncovered question{totalGaps === 1 ? "" : "s"}.
      </div>

      {loading ? (
        <div className="rounded-3xl border border-stone-200 bg-white p-10 text-center text-sm text-stone-500">
          Loading Policy Gap Radar…
        </div>
      ) : groups.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center text-sm text-stone-500">
          No policy gaps logged yet. Ask Aria an uncovered question (e.g., &ldquo;Do you ship abroad?&rdquo;) and she will offer a human handoff and log the gap here.
        </div>
      ) : (
        <div className="space-y-4">
          {groups.map((group) => {
            const draftValue =
              draftEdits[group.topic_key] !== undefined
                ? draftEdits[group.topic_key]
                : group.draft_policy;

            return (
              <article
                key={group.topic_key}
                className="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-stone-100 pb-3">
                  <div>
                    <h2 className="text-base font-bold text-stone-900">{group.title}</h2>
                    <p className="font-mono text-[11px] text-stone-400">
                      topic: {group.topic_key}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span className="rounded-full bg-rose-50 px-3 py-1 font-semibold text-rose-800 border border-rose-200">
                      Count: {group.count}
                    </span>
                    <span className="rounded-full bg-amber-50 px-3 py-1 font-semibold text-amber-800 border border-amber-200">
                      Handoffs: {group.handoff_count}
                    </span>
                    {group.languages.map((lang) => (
                      <span
                        key={lang}
                        className="rounded-full bg-sky-50 px-2.5 py-1 font-medium text-sky-800 border border-sky-200"
                      >
                        {lang}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs text-stone-600">
                  <span className="font-semibold">Call IDs:</span>
                  {group.call_ids.map((cid) => (
                    <span
                      key={cid}
                      className="rounded-md bg-stone-100 px-2 py-0.5 font-mono text-[11px] text-stone-800"
                    >
                      {cid}
                    </span>
                  ))}
                </div>

                <div className="mt-3 space-y-1.5">
                  <p className="text-xs font-semibold text-stone-700">
                    Questions Asked ({group.questions.length})
                  </p>
                  {group.questions.map((q, idx) => (
                    <div
                      key={q.id || idx}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-stone-50 px-3 py-2 text-xs"
                    >
                      <span className="text-stone-800">&ldquo;{q.question}&rdquo;</span>
                      <span className="font-mono text-[11px] text-stone-500">
                        {q.language} · {q.call_id || "—"}
                      </span>
                    </div>
                  ))}
                </div>

                <div className="mt-4">
                  <label className="text-xs font-semibold text-stone-700">
                    Draft Policy (edit &amp; export — never auto-applied)
                  </label>
                  <textarea
                    rows={3}
                    value={draftValue}
                    onChange={(e) =>
                      setDraftEdits((prev) => ({
                        ...prev,
                        [group.topic_key]: e.target.value,
                      }))
                    }
                    className="mt-1.5 w-full rounded-xl border border-stone-200 bg-stone-50 p-3 text-xs text-stone-800 focus:border-stone-400 focus:outline-none"
                  />
                  <div className="mt-2 flex flex-wrap items-center justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => handleCopyDraft(group)}
                      className="inline-flex items-center gap-1 rounded-xl border border-stone-200 bg-white px-3 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-50"
                    >
                      {copiedKey === group.topic_key ? (
                        <>
                          <Check className="h-3.5 w-3.5 text-emerald-600" />
                          Copied
                        </>
                      ) : (
                        <>
                          <Copy className="h-3.5 w-3.5" />
                          Copy Draft
                        </>
                      )}
                    </button>
                    <button
                      type="button"
                      disabled={savingKey === group.topic_key}
                      onClick={() => handleSaveDraft(group)}
                      className="rounded-xl bg-stone-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-stone-800 disabled:opacity-50"
                    >
                      {savingKey === group.topic_key ? "Saving…" : "Save Draft"}
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </main>
  );
}
