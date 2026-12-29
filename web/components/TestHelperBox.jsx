"use client";

import React from "react";
import { RefreshCw, RotateCcw } from "lucide-react";

const STATUS_STYLE = {
  Processing: "bg-sky-50 text-sky-800 border-sky-200",
  Shipped: "bg-indigo-50 text-indigo-800 border-indigo-200",
  "Out for Delivery": "bg-amber-50 text-amber-800 border-amber-200",
  Delivered: "bg-emerald-50 text-emerald-800 border-emerald-200",
  Cancelled: "bg-rose-50 text-rose-800 border-rose-200",
};

export default function TestHelperBox({
  orders,
  loading,
  resetting,
  error,
  onRefresh,
  onReset,
}) {
  return (
    <section className="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 pb-3">
        <div>
          <h2 className="text-base font-semibold text-stone-900">
            Test Helper · Demo Orders
          </h2>
          <p className="text-xs text-stone-500">
            Use these order IDs &amp; last 4 phone digits when talking to Aria.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            title="Refresh orders"
            className="inline-flex items-center gap-1 rounded-xl border border-stone-200 bg-stone-50 px-2.5 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-100 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <button
            type="button"
            onClick={onReset}
            disabled={resetting}
            className="inline-flex items-center gap-1.5 rounded-xl bg-stone-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-stone-800 disabled:opacity-50"
          >
            <RotateCcw className={`h-3.5 w-3.5 ${resetting ? "animate-spin" : ""}`} />
            {resetting ? "Resetting…" : "Reset demo data"}
          </button>
        </div>
      </div>

      {error && (
        <p className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </p>
      )}

      <div className="mt-3 space-y-2.5">
        {orders.map((order) => {
          const badgeStyle =
            STATUS_STYLE[order.status] || "bg-stone-100 text-stone-700 border-stone-200";
          return (
            <div
              key={order.order_id}
              className="rounded-2xl border border-stone-100 bg-stone-50/70 p-3 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-bold text-stone-900">
                    {order.order_id}
                  </span>
                  <span className="rounded-md bg-white px-2 py-0.5 font-mono font-semibold text-stone-700 ring-1 ring-stone-200">
                    ****{order.phone_last4}
                  </span>
                  <span className="font-medium text-stone-800">
                    {order.customer_name}
                  </span>
                </div>
                <span
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${badgeStyle}`}
                >
                  {order.status}
                </span>
              </div>
              <p className="mt-1.5 text-stone-700">
                {order.item} · ₹{order.amount_inr.toLocaleString("en-IN")}{" "}
                {order.payment_method}
              </p>
              <p className="mt-0.5 text-[11px] text-stone-500">{order.notes}</p>
            </div>
          );
        })}
        {!loading && orders.length === 0 && (
          <p className="py-4 text-center text-xs text-stone-500">
            No demo orders loaded yet.
          </p>
        )}
      </div>
    </section>
  );
}
