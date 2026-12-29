"use client";

import React, { useRef, useState } from "react";
import { RotateCcw, Sliders, Volume2 } from "lucide-react";

const TONES = ["Friendly", "Formal", "Empathetic"];
const LANGUAGES = ["Auto", "English", "Hindi", "Hinglish"];
const LENGTHS = ["Short", "Detailed"];
const VOICES = [
  { id: "priya", name: "Priya", desc: "Warm & Clear" },
  { id: "ritu", name: "Ritu", desc: "Crisp & Professional" },
  { id: "simran", name: "Simran", desc: "Soft & Calm" },
];

export default function ControlPanel({
  settings,
  inCall,
  saving,
  syncNotice,
  error,
  onChangeSetting,
  onReset,
}) {
  const [previewingVoice, setPreviewingVoice] = useState("");
  const [previewError, setPreviewError] = useState("");
  const [customDraft, setCustomDraft] = useState(null);
  const audioRef = useRef(null);

  const displayedCustom =
    customDraft !== null ? customDraft : settings.custom_instructions || "";

  const handlePreview = async (voiceId) => {
    setPreviewError("");
    setPreviewingVoice(voiceId);
    try {
      if (audioRef.current) {
        audioRef.current.pause();
      }
      const res = await fetch("/api/tts-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ voice: voiceId, speed: settings.speed }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.error || "Preview unavailable");
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => URL.revokeObjectURL(url);
      await audio.play();
    } catch (err) {
      setPreviewError(err?.message || "Could not play voice preview.");
    } finally {
      setPreviewingVoice("");
    }
  };

  return (
    <section className="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 pb-3">
        <div className="flex items-center gap-2">
          <Sliders className="h-4 w-4 text-rose-700" />
          <div>
            <h2 className="text-base font-semibold text-stone-900">
              Voice Control Panel
            </h2>
            <p className="text-xs text-stone-500">
              {inCall
                ? "Live call active: speed, tone, length & instructions update on Aria's next reply."
                : "Settings persist across refreshes. Policies always win."}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => {
            setCustomDraft(null);
            onReset();
          }}
          disabled={saving}
          className="inline-flex items-center gap-1.5 rounded-xl border border-stone-200 bg-stone-50 px-3 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-100 disabled:opacity-50"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset to default
        </button>
      </div>

      {(error || previewError) && (
        <p className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error || previewError}
        </p>
      )}
      {syncNotice && (
        <p className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
          {syncNotice}
        </p>
      )}

      <div className="mt-4 space-y-4 text-sm">
        {/* Speed */}
        <div>
          <div className="flex items-center justify-between">
            <label htmlFor="aria-speed" className="text-xs font-semibold text-stone-700">
              Speed: <span className="font-mono text-stone-900">{Number(settings.speed).toFixed(2)}x</span>
            </label>
            <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
              Live mid-call
            </span>
          </div>
          <input
            id="aria-speed"
            type="range"
            min="0.7"
            max="1.3"
            step="0.05"
            value={settings.speed}
            onChange={(e) => onChangeSetting({ speed: parseFloat(e.target.value) })}
            className="mt-1.5 w-full accent-stone-900"
          />
          <div className="flex justify-between text-[10px] text-stone-400">
            <span>0.7x (Slower)</span>
            <span>1.0x</span>
            <span>1.3x (Faster)</span>
          </div>
        </div>

        {/* Tone */}
        <div>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-stone-700">Tone</span>
            <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
              Live mid-call
            </span>
          </div>
          <div className="mt-1.5 grid grid-cols-3 gap-2">
            {TONES.map((tone) => {
              const active = settings.tone === tone;
              return (
                <button
                  key={tone}
                  type="button"
                  onClick={() => onChangeSetting({ tone })}
                  className={`rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                    active
                      ? "border-stone-900 bg-stone-900 text-white"
                      : "border-stone-200 bg-stone-50 text-stone-700 hover:bg-stone-100"
                  }`}
                >
                  {tone}
                </button>
              );
            })}
          </div>
        </div>

        {/* Voice + Preview */}
        <div>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-stone-700">Voice</span>
            <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
              Applies from next call
            </span>
          </div>
          <div className="mt-1.5 space-y-2">
            {VOICES.map((v) => {
              const selected = settings.voice === v.id;
              return (
                <div
                  key={v.id}
                  className={`flex items-center justify-between rounded-xl border px-3 py-2 ${
                    selected
                      ? "border-stone-900 bg-stone-50"
                      : "border-stone-200 bg-white"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => onChangeSetting({ voice: v.id })}
                    className="flex flex-1 items-center gap-2 text-left"
                  >
                    <span
                      className={`h-3 w-3 rounded-full border ${
                        selected ? "border-stone-900 bg-stone-900" : "border-stone-400"
                      }`}
                    />
                    <span>
                      <span className="block text-xs font-semibold text-stone-900">
                        {v.name}
                      </span>
                      <span className="block text-[11px] text-stone-500">{v.desc}</span>
                    </span>
                  </button>
                  <button
                    type="button"
                    disabled={previewingVoice === v.id}
                    onClick={() => handlePreview(v.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-stone-200 bg-white px-2.5 py-1 text-xs font-medium text-stone-700 hover:bg-stone-100 disabled:opacity-50"
                  >
                    <Volume2 className="h-3.5 w-3.5" />
                    {previewingVoice === v.id ? "Playing…" : "Preview"}
                  </button>
                </div>
              );
            })}
          </div>
        </div>

        {/* Language & Reply Length */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <div className="flex items-center justify-between">
              <label htmlFor="aria-lang" className="text-xs font-semibold text-stone-700">
                Language
              </label>
              <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                Applies from next call
              </span>
            </div>
            <select
              id="aria-lang"
              value={settings.language}
              onChange={(e) => onChangeSetting({ language: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-xs font-medium text-stone-800"
            >
              {LANGUAGES.map((lang) => (
                <option key={lang} value={lang}>
                  {lang}
                </option>
              ))}
            </select>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-stone-700">Reply length</span>
              <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                Live mid-call
              </span>
            </div>
            <div className="mt-1.5 grid grid-cols-2 gap-2">
              {LENGTHS.map((len) => {
                const active = settings.reply_length === len;
                return (
                  <button
                    key={len}
                    type="button"
                    onClick={() => onChangeSetting({ reply_length: len })}
                    className={`rounded-xl border px-3 py-2 text-xs font-semibold ${
                      active
                        ? "border-stone-900 bg-stone-900 text-white"
                        : "border-stone-200 bg-stone-50 text-stone-700 hover:bg-stone-100"
                    }`}
                  >
                    {len}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Custom instructions */}
        <div>
          <div className="flex items-center justify-between">
            <label htmlFor="aria-custom" className="text-xs font-semibold text-stone-700">
              Custom instructions
            </label>
            <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
              Live mid-call
            </span>
          </div>
          <textarea
            id="aria-custom"
            rows={3}
            value={displayedCustom}
            onChange={(e) => setCustomDraft(e.target.value)}
            placeholder="e.g., Tell customers about this week's offer, 10% off orders above ₹999."
            className="mt-1.5 w-full rounded-xl border border-stone-200 bg-stone-50 p-2.5 text-xs text-stone-800 placeholder:text-stone-400 focus:border-stone-400 focus:outline-none"
          />
          <div className="mt-1.5 flex items-center justify-between">
            <span className="text-[11px] text-stone-400">
              No instruction can override brand policies.
            </span>
            <button
              type="button"
              disabled={saving}
              onClick={() => {
                onChangeSetting({ custom_instructions: displayedCustom });
                setCustomDraft(null);
              }}
              className="rounded-lg bg-stone-900 px-3 py-1 text-xs font-semibold text-white hover:bg-stone-800 disabled:opacity-50"
            >
              {saving ? "Saving…" : "Apply instructions"}
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
