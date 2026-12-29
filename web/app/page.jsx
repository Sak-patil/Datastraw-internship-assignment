"use client";

import React, { useCallback, useEffect, useState } from "react";
import CallPanel from "@/components/CallPanel";
import HandoffCard from "@/components/HandoffCard";
import TestHelperBox from "@/components/TestHelperBox";

export default function HomePage() {
  const [orders, setOrders] = useState([]);
  const [ordersLoading, setOrdersLoading] = useState(true);
  const [resetting, setResetting] = useState(false);
  const [ordersError, setOrdersError] = useState("");
  const [handoff, setHandoff] = useState(null);

  const fetchOrders = useCallback(async () => {
    setOrdersLoading(true);
    setOrdersError("");
    try {
      const res = await fetch("/api/orders", { cache: "no-store" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to load orders");
      setOrders(data.orders || []);
    } catch (err) {
      setOrdersError(err?.message || "Could not load orders.");
    } finally {
      setOrdersLoading(false);
    }
  }, []);

  const handleResetDemo = useCallback(async () => {
    setResetting(true);
    setOrdersError("");
    try {
      const res = await fetch("/api/orders/reset", { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to reset demo data");
      setOrders(data.orders || []);
      setHandoff(null);
    } catch (err) {
      setOrdersError(err?.message || "Could not reset demo data.");
    } finally {
      setResetting(false);
    }
  }, []);

  useEffect(() => {
    fetchOrders();
  }, [fetchOrders]);

  return (
    <main className="mx-auto flex min-h-screen max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-rose-700">
            Aura Skincare
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-stone-900">
            Aria Voice Support Agent
          </h1>
        </div>
        <span className="rounded-full border border-stone-200 bg-white px-3 py-1 text-xs font-medium text-stone-600">
          Stage 2 · Tools &amp; Guardrails
        </span>
      </header>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="flex flex-col gap-6 lg:col-span-7">
          <CallPanel
            onOrdersChanged={fetchOrders}
            onHandoff={(payload) => setHandoff(payload)}
            onCallStarted={() => setHandoff(null)}
          />
          <HandoffCard handoff={handoff} onDismiss={() => setHandoff(null)} />
        </div>

        <div className="lg:col-span-5">
          <TestHelperBox
            orders={orders}
            loading={ordersLoading}
            resetting={resetting}
            error={ordersError}
            onRefresh={fetchOrders}
            onReset={handleResetDemo}
          />
        </div>
      </div>
    </main>
  );
}
