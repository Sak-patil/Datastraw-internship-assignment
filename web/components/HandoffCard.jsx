"use client";

import React from "react";
import { UserCheck, X } from "lucide-react";

export default function HandoffCard({ handoff, onDismiss }) {
  if (!handoff) return null;

  return (
    <section className="rounded-3xl border border-amber-300 bg-amber-50 p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-200/70 text-amber-900">
            <UserCheck className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-amber-950">
              Simulated Human Handoff Active
            </h3>
            <p className="text-xs text-amber-800">
              Context transferred so the customer does not need to repeat themselves.
            </p>
          </div>
        </div>
        {onDismiss && (
          <button
            type="button"
            onClick={onDismiss}
            aria-label="Dismiss handoff card"
            className="rounded-lg p-1 text-amber-800 hover:bg-amber-200/60"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <dl className="mt-4 grid grid-cols-1 gap-2.5 text-sm sm:grid-cols-3">
        <div className="rounded-xl bg-white/80 p-3">
          <dt className="text-xs font-medium text-stone-500">Customer</dt>
          <dd className="font-semibold text-stone-900">
            {handoff.customer_name || "Unverified"}
          </dd>
        </div>
        <div className="rounded-xl bg-white/80 p-3">
          <dt className="text-xs font-medium text-stone-500">Order</dt>
          <dd className="font-mono font-semibold text-stone-900">
            {handoff.order_id || "Unverified"}
          </dd>
        </div>
        <div className="rounded-xl bg-white/80 p-3">
          <dt className="text-xs font-medium text-stone-500">Reason</dt>
          <dd className="font-semibold text-amber-900">{handoff.reason}</dd>
        </div>
      </dl>

      <div className="mt-3 rounded-xl bg-white/80 p-3 text-sm text-stone-800">
        <span className="text-xs font-semibold uppercase tracking-wide text-stone-500">
          Summary:{" "}
        </span>
        {handoff.summary}
      </div>
    </section>
  );
}
