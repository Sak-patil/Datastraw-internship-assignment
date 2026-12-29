"use client";

import React, { useCallback, useEffect, useState } from "react";
import CallPanel from "@/components/CallPanel";
import ControlPanel from "@/components/ControlPanel";
import HandoffCard from "@/components/HandoffCard";
import TestHelperBox from "@/components/TestHelperBox";

const DEFAULT_SETTINGS = {
  speed: 1.0,
  tone: "Friendly",
  voice: "priya",
  language: "Auto",
  reply_length: "Short",
  custom_instructions: "",
};

export default function HomePage() {
  const [orders, setOrders] = useState([]);
  const [ordersLoading, setOrdersLoading] = useState(true);
  const [resetting, setResetting] = useState(false);
  const [ordersError, setOrdersError] = useState("");
  const [handoff, setHandoff] = useState(null);

  const [settings, setSettings] = useState(DEFAULT_SETTINGS);
  const [settingsVersion, setSettingsVersion] = useState(0);
  const [settingsSaving, setSettingsSaving] = useState(false);
  const [settingsError, setSettingsError] = useState("");
  const [syncNotice, setSyncNotice] = useState("");
  const [inCall, setInCall] = useState(false);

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

  const fetchSettings = useCallback(async () => {
    try {
      const res = await fetch("/api/settings", { cache: "no-store" });
      const data = await res.json();
      if (res.ok && data.settings) {
        setSettings(data.settings);
      }
    } catch {
      // Keep default settings if offline
    }
  }, []);

  const handleChangeSetting = useCallback(async (patch) => {
    setSettingsError("");
    setSyncNotice("");
    setSettings((prev) => ({ ...prev, ...patch }));
    setSettingsVersion((v) => v + 1);
    setSettingsSaving(true);
    try {
      const res = await fetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to save settings");
      if (data.settings) setSettings(data.settings);
    } catch (err) {
      setSettingsError(err?.message || "Could not save settings.");
    } finally {
      setSettingsSaving(false);
    }
  }, []);

  const handleResetSettings = useCallback(async () => {
    setSettingsError("");
    setSyncNotice("");
    setSettingsSaving(true);
    try {
      const res = await fetch("/api/settings/reset", { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to reset settings");
      const next = data.settings || DEFAULT_SETTINGS;
      setSettings(next);
      setSettingsVersion((v) => v + 1);
      setSyncNotice("Settings reset to defaults.");
    } catch (err) {
      setSettingsError(err?.message || "Could not reset settings.");
    } finally {
      setSettingsSaving(false);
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
    fetchSettings();
  }, [fetchOrders, fetchSettings]);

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
          Stage 3 · Voice Control Panel
        </span>
      </header>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="flex flex-col gap-6 lg:col-span-7">
          <CallPanel
            liveSettings={settings}
            settingsVersion={settingsVersion}
            onOrdersChanged={fetchOrders}
            onHandoff={(payload) => setHandoff(payload)}
            onCallStarted={() => {
              setHandoff(null);
              setInCall(true);
            }}
            onCallEnded={() => setInCall(false)}
            onSettingsApplied={(ev) =>
              setSyncNotice(
                `Applied live (${Number(ev.speed).toFixed(2)}x · ${ev.tone}) for Aria's next reply.`
              )
            }
          />
          <HandoffCard handoff={handoff} onDismiss={() => setHandoff(null)} />
          <TestHelperBox
            orders={orders}
            loading={ordersLoading}
            resetting={resetting}
            error={ordersError}
            onRefresh={fetchOrders}
            onReset={handleResetDemo}
          />
        </div>

        <div className="lg:col-span-5">
          <ControlPanel
            settings={settings}
            inCall={inCall}
            saving={settingsSaving}
            syncNotice={syncNotice}
            error={settingsError}
            onChangeSetting={handleChangeSetting}
            onReset={handleResetSettings}
          />
        </div>
      </div>
    </main>
  );
}
