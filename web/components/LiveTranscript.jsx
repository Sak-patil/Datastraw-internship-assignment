"use client";

import React, { useEffect, useRef } from "react";
import { MessageSquareText } from "lucide-react";

function formatTime(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  } catch {
    return "";
  }
}

function latencyBadgeClass(ms) {
  if (ms < 1500) return "bg-emerald-50 text-emerald-700 border-emerald-200";
  if (ms < 2000) return "bg-amber-50 text-amber-800 border-amber-200";
  return "bg-rose-50 text-rose-700 border-rose-200";
}

export default function LiveTranscript({ lines, callId, inCall }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [lines.length]);

  return (
    <section className="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between border-b border-stone-100 pb-3">
        <div className="flex items-center gap-2">
          <MessageSquareText className="h-4 w-4 text-rose-700" />
          <h2 className="text-base font-semibold text-stone-900">Live Transcript</h2>
        </div>
        {callId && (
          <span className="rounded-lg bg-stone-100 px-2.5 py-0.5 font-mono text-xs text-stone-600">
            {callId}
          </span>
        )}
      </div>

      <div className="mt-3 max-h-72 space-y-2.5 overflow-y-auto pr-1">
        {lines.length === 0 ? (
          <p className="py-6 text-center text-xs text-stone-400">
            {inCall
              ? "Listening… transcript and reply timings will appear here as you speak."
              : "Start a call to view the live transcript with timestamps and response times."}
          </p>
        ) : (
          lines.map((line, idx) => {
            const isAria = line.speaker === "aria";
            return (
              <div
                key={`${idx}-${line.timestamp}`}
                className={`rounded-2xl border p-3 text-xs ${
                  isAria
                    ? "border-rose-100 bg-rose-50/40"
                    : "border-stone-200 bg-stone-50"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-stone-800">
                    {isAria ? "Aria" : "Customer"}
                  </span>
                  <div className="flex items-center gap-2">
                    {isAria && typeof line.response_ms === "number" && (
                      <span
                        className={`rounded-full border px-2 py-0.5 font-mono text-[10px] font-semibold ${latencyBadgeClass(
                          line.response_ms
                        )}`}
                      >
                        {line.response_ms} ms
                      </span>
                    )}
                    <span className="font-mono text-[10px] text-stone-400">
                      {formatTime(line.timestamp)}
                    </span>
                  </div>
                </div>
                <p className="mt-1 text-sm text-stone-800">{line.text}</p>
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>
    </section>
  );
}
