"use client";

import React, { useState } from "react";
import { Clock, FileJson, History, RefreshCw, Wrench } from "lucide-react";

const RESOLUTION_STYLE = {
  RESOLVED: "bg-emerald-50 text-emerald-800 border-emerald-200",
  HANDED_OFF: "bg-amber-50 text-amber-800 border-amber-200",
  UNRESOLVED: "bg-rose-50 text-rose-700 border-rose-200",
  IN_PROGRESS: "bg-sky-50 text-sky-800 border-sky-200",
};

function formatTime(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleString([], {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}

export default function CallHistoryPanel({ calls, loading, error, onRefresh }) {
  const [selectedId, setSelectedId] = useState("");
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");

  const handleSelectCall = async (callId) => {
    if (selectedId === callId && detail) {
      setSelectedId("");
      setDetail(null);
      return;
    }
    setSelectedId(callId);
    setDetailLoading(true);
    setDetailError("");
    try {
      const res = await fetch(`/api/calls/${encodeURIComponent(callId)}`, {
        cache: "no-store",
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to load call detail");
      setDetail(data);
    } catch (err) {
      setDetailError(err?.message || "Could not load call record.");
    } finally {
      setDetailLoading(false);
    }
  };

  const structuredRecord = detail?.call
    ? {
        call_id: detail.call.call_id,
        customer_intent: detail.call.customer_intent,
        order_id: detail.call.order_id,
        customer_verified: detail.call.customer_verified,
        resolution_status: detail.call.resolution_status,
        tools_used: detail.call.tools_used || [],
        handed_off_to_human: detail.call.handed_off_to_human,
        language: detail.call.language,
        customer_sentiment: detail.call.customer_sentiment,
        voice_settings: detail.call.voice_settings || {},
        call_summary: detail.call.call_summary,
      }
    : null;

  return (
    <section className="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 pb-3">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-rose-700" />
          <div>
            <h2 className="text-base font-semibold text-stone-900">
              Call History &amp; Structured Records
            </h2>
            <p className="text-xs text-stone-500">
              Saved in PostgreSQL across refreshes. Click any call to inspect its JSON record, transcript, and tools.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-1 rounded-xl border border-stone-200 bg-stone-50 px-3 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-100 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {(error || detailError) && (
        <p className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error || detailError}
        </p>
      )}

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="space-y-2 lg:col-span-5">
          {calls.length === 0 ? (
            <p className="rounded-2xl border border-dashed border-stone-200 py-8 text-center text-xs text-stone-400">
              No completed calls recorded yet.
            </p>
          ) : (
            calls.map((c) => {
              const active = selectedId === c.call_id;
              const badge =
                RESOLUTION_STYLE[c.resolution_status] ||
                "bg-stone-100 text-stone-700 border-stone-200";
              return (
                <button
                  key={c.call_id}
                  type="button"
                  onClick={() => handleSelectCall(c.call_id)}
                  className={`w-full rounded-2xl border p-3 text-left text-xs transition ${
                    active
                      ? "border-stone-900 bg-stone-50"
                      : "border-stone-200 bg-white hover:bg-stone-50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-bold text-stone-900">
                      {c.call_id}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badge}`}
                    >
                      {c.resolution_status}
                    </span>
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-stone-600">
                    <span className="font-medium">{c.customer_intent}</span>
                    <span>· {c.language}</span>
                    {c.order_id && <span className="font-mono">· {c.order_id}</span>}
                  </div>
                  <p className="mt-1 line-clamp-2 text-[11px] text-stone-500">
                    {c.call_summary || "Call in progress…"}
                  </p>
                  <p className="mt-1 flex items-center gap-1 text-[10px] text-stone-400">
                    <Clock className="h-3 w-3" />
                    {formatTime(c.started_at)}
                  </p>
                </button>
              );
            })
          )}
        </div>

        <div className="lg:col-span-7">
          {detailLoading ? (
            <div className="rounded-2xl border border-stone-200 p-8 text-center text-xs text-stone-500">
              Loading call record…
            </div>
          ) : !detail ? (
            <div className="rounded-2xl border border-dashed border-stone-200 p-8 text-center text-xs text-stone-400">
              Select a call on the left to inspect its structured record, full transcript, and tool logs.
            </div>
          ) : (
            <div className="space-y-4 rounded-2xl border border-stone-200 bg-stone-50/60 p-4">
              <div>
                <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-stone-800">
                  <FileJson className="h-3.5 w-3.5 text-rose-700" />
                  Structured Call Record
                </div>
                <pre className="max-h-60 overflow-x-auto rounded-xl bg-stone-900 p-3 font-mono text-[11px] text-stone-100">
                  {JSON.stringify(structuredRecord, null, 2)}
                </pre>
              </div>

              <div>
                <h4 className="mb-1.5 text-xs font-semibold text-stone-800">
                  Transcript ({detail.transcripts?.length || 0})
                </h4>
                <div className="max-h-48 space-y-1.5 overflow-y-auto">
                  {(detail.transcripts || []).map((t, idx) => (
                    <div
                      key={t.id || idx}
                      className="rounded-xl border border-stone-200 bg-white px-3 py-2 text-xs"
                    >
                      <div className="flex items-center justify-between text-[10px] text-stone-400">
                        <span className="font-semibold text-stone-700">
                          {t.speaker === "aria" ? "Aria" : "Customer"}
                        </span>
                        <span>
                          {typeof t.response_ms === "number" ? `${t.response_ms} ms · ` : ""}
                          {formatTime(t.created_at)}
                        </span>
                      </div>
                      <p className="mt-0.5 text-stone-800">{t.text}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-stone-800">
                  <Wrench className="h-3.5 w-3.5 text-rose-700" />
                  Tool Logs ({detail.tool_logs?.length || 0})
                </div>
                {(detail.tool_logs || []).length === 0 ? (
                  <p className="text-xs text-stone-400">No tools called during this call.</p>
                ) : (
                  <div className="space-y-1.5">
                    {detail.tool_logs.map((tl, idx) => (
                      <div
                        key={tl.id || idx}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-stone-200 bg-white px-3 py-2 text-xs"
                      >
                        <span className="font-mono font-semibold text-stone-900">
                          {tl.tool_name}
                        </span>
                        <span className="text-[11px] text-stone-600">
                          {tl.result}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
