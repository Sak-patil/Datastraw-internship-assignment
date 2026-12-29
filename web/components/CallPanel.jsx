"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  BarVisualizer,
  LiveKitRoom,
  RoomAudioRenderer,
  useConnectionState,
  useLocalParticipant,
  useRoomContext,
  useVoiceAssistant,
} from "@livekit/components-react";
import { ConnectionState, RoomEvent } from "livekit-client";
import { AlertCircle, Mic, MicOff, Phone, PhoneOff } from "lucide-react";

const STATUS_BADGE = {
  disconnected: { label: "Idle", classes: "bg-stone-100 text-stone-700 border-stone-200" },
  connecting: { label: "Connecting…", classes: "bg-amber-50 text-amber-800 border-amber-200" },
  initializing: { label: "Waking Aria…", classes: "bg-amber-50 text-amber-800 border-amber-200" },
  listening: { label: "Listening", classes: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  thinking: { label: "Thinking", classes: "bg-sky-50 text-sky-800 border-sky-200" },
  speaking: { label: "Speaking", classes: "bg-rose-50 text-rose-800 border-rose-200" },
};

function ActiveCallStage({
  liveSettings,
  settingsVersion,
  onEndCall,
  onOrdersChanged,
  onHandoff,
  onSettingsApplied,
  onCallId,
  onTranscriptLine,
  onCallFinalized,
  onCallError,
}) {
  const { state, audioTrack } = useVoiceAssistant();
  const connectionState = useConnectionState();
  const { localParticipant } = useLocalParticipant();
  const room = useRoomContext();
  const [muted, setMuted] = useState(false);
  const lastSentVersionRef = useRef(settingsVersion);

  const badge = STATUS_BADGE[state] || STATUS_BADGE.connecting;

  useEffect(() => {
    if (!room) return undefined;

    const handleData = (payload, _participant, _kind, topic) => {
      if (topic !== "aria.events") return;
      try {
        const text = new TextDecoder().decode(payload);
        const event = JSON.parse(text);
        if (event.type === "call_started" && event.call_id && onCallId) {
          onCallId(event.call_id);
        } else if (event.type === "transcript" && onTranscriptLine) {
          onTranscriptLine(event);
        } else if (event.type === "order_updated" && onOrdersChanged) {
          onOrdersChanged();
        } else if (event.type === "human_handoff" && event.handoff && onHandoff) {
          onHandoff(event.handoff);
        } else if (event.type === "settings_applied" && onSettingsApplied) {
          onSettingsApplied(event);
        } else if (event.type === "call_finalized" && onCallFinalized) {
          onCallFinalized(event.record);
        } else if (event.type === "call_error" && onCallError) {
          onCallError(event);
        }
      } catch (err) {
        console.warn("Failed to parse aria.events payload:", err);
      }
    };

    room.on(RoomEvent.DataReceived, handleData);
    return () => {
      room.off(RoomEvent.DataReceived, handleData);
    };
  }, [
    room,
    onCallId,
    onTranscriptLine,
    onOrdersChanged,
    onHandoff,
    onSettingsApplied,
    onCallFinalized,
    onCallError,
  ]);

  useEffect(() => {
    if (
      connectionState !== ConnectionState.Connected ||
      !localParticipant ||
      settingsVersion === lastSentVersionRef.current
    ) {
      return;
    }
    lastSentVersionRef.current = settingsVersion;
    const payload = JSON.stringify({
      speed: liveSettings.speed,
      tone: liveSettings.tone,
      reply_length: liveSettings.reply_length,
      custom_instructions: liveSettings.custom_instructions,
    });
    const bytes = new TextEncoder().encode(payload);
    localParticipant
      .publishData(bytes, { reliable: true, topic: "aria.settings" })
      .catch((err) => console.warn("Failed to send live settings:", err));
  }, [connectionState, localParticipant, liveSettings, settingsVersion]);

  const toggleMute = async () => {
    const nextMuted = !muted;
    await localParticipant.setMicrophoneEnabled(!nextMuted);
    setMuted(nextMuted);
  };

  return (
    <div className="flex flex-col items-center gap-6 py-4">
      <div className="flex items-center gap-3">
        <span
          className={`inline-flex items-center gap-2 rounded-full border px-4 py-1.5 text-sm font-semibold ${badge.classes}`}
        >
          <span className="h-2.5 w-2.5 rounded-full bg-current animate-pulse" />
          {badge.label}
        </span>
        <span className="text-xs text-stone-500">
          Room: {connectionState === ConnectionState.Connected ? "Connected" : connectionState}
        </span>
      </div>

      <div className="flex h-28 w-full max-w-sm items-center justify-center rounded-2xl border border-stone-200 bg-stone-50 px-6">
        {audioTrack ? (
          <BarVisualizer
            state={state}
            trackRef={audioTrack}
            barCount={7}
            className="flex h-16 items-center gap-2"
          />
        ) : (
          <p className="text-sm text-stone-500">
            Waiting for Aria to join the call… (first call may take a few seconds)
          </p>
        )}
      </div>

      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={toggleMute}
          className="inline-flex items-center gap-2 rounded-xl border border-stone-300 bg-white px-4 py-2.5 text-sm font-medium text-stone-700 hover:bg-stone-50"
        >
          {muted ? <MicOff className="h-4 w-4 text-rose-600" /> : <Mic className="h-4 w-4" />}
          {muted ? "Mic Muted" : "Mic On"}
        </button>

        <button
          type="button"
          onClick={onEndCall}
          className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-rose-700"
        >
          <PhoneOff className="h-4 w-4" />
          End Call
        </button>
      </div>

      <RoomAudioRenderer muted={false} />
    </div>
  );
}

export default function CallPanel({
  liveSettings,
  settingsVersion,
  onOrdersChanged,
  onHandoff,
  onCallStarted,
  onCallEnded,
  onSettingsApplied,
  onCallId,
  onTranscriptLine,
  onCallFinalized,
}) {
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState({ code: "", message: "" });

  const handleStartCall = useCallback(async () => {
    setError({ code: "", message: "" });
    setLoading(true);
    if (onCallStarted) onCallStarted();

    try {
      if (!navigator?.mediaDevices?.getUserMedia) {
        throw {
          code: "MIC_BLOCKED",
          message:
            "This browser does not support microphone access (use Chrome over HTTPS or localhost).",
        };
      }
      const micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      micStream.getTracks().forEach((track) => track.stop());

      const res = await fetch("/api/token", { method: "POST" });
      const data = await res.json();
      if (!res.ok || !data.token || !data.serverUrl) {
        const code = res.status === 429 ? "RATE_LIMIT" : "PROVIDER_DOWN";
        throw { code, message: data.error || "Could not start call session." };
      }

      setSession(data);
    } catch (err) {
      const blocked =
        err?.name === "NotAllowedError" ||
        err?.name === "PermissionDeniedError" ||
        err?.code === "MIC_BLOCKED";
      setError({
        code: blocked ? "MIC_BLOCKED" : err?.code || "PROVIDER_DOWN",
        message: blocked
          ? "Microphone access was blocked. Allow microphone permission in Chrome and click Start Call again."
          : err?.message || "Voice provider connection failed. Please try again.",
      });
      setSession(null);
      if (onCallEnded) onCallEnded();
    } finally {
      setLoading(false);
    }
  }, [onCallStarted, onCallEnded]);

  const handleEndCall = useCallback(() => {
    setSession(null);
    if (onCallEnded) onCallEnded();
    if (onOrdersChanged) onOrdersChanged();
  }, [onCallEnded, onOrdersChanged]);

  const errorTitle =
    error.code === "MIC_BLOCKED"
      ? "Microphone Blocked"
      : error.code === "RATE_LIMIT"
      ? "Rate Limit Reached"
      : "Provider Unavailable";

  return (
    <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-stone-100 pb-4">
        <div>
          <h2 className="text-lg font-semibold text-stone-900">Talk to Aria</h2>
          <p className="text-sm text-stone-500">
            Hands-free voice support in English, Hindi, or Hinglish.
          </p>
        </div>
        {session && (
          <span className="rounded-lg bg-stone-100 px-3 py-1 font-mono text-xs text-stone-600">
            {session.roomName}
          </span>
        )}
      </div>

      {error.message && (
        <div
          role="alert"
          className="mt-4 flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-sm text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">{errorTitle}</p>
            <p className="text-xs">{error.message}</p>
          </div>
        </div>
      )}

      {!session ? (
        <div className="flex flex-col items-center gap-4 py-10 text-center">
          <button
            type="button"
            disabled={loading}
            onClick={handleStartCall}
            className="inline-flex items-center gap-2.5 rounded-2xl bg-stone-900 px-7 py-3.5 text-base font-semibold text-white shadow-sm transition hover:bg-stone-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Phone className="h-5 w-5" />
            {loading ? "Starting Call…" : "Start Call"}
          </button>
          <p className="max-w-md text-xs text-stone-500">
            Click Start Call and ask about an order, cancellation, return, or damaged product.
          </p>
        </div>
      ) : (
        <LiveKitRoom
          token={session.token}
          serverUrl={session.serverUrl}
          connect={true}
          audio={true}
          video={false}
          onDisconnected={() => {
            setSession(null);
            if (onCallEnded) onCallEnded();
            if (onOrdersChanged) onOrdersChanged();
          }}
          onError={(lkErr) => {
            setError({
              code: "PROVIDER_DOWN",
              message:
                lkErr?.message ||
                "Voice connection error. Please try starting the call again.",
            });
            setSession(null);
            if (onCallEnded) onCallEnded();
          }}
        >
          <ActiveCallStage
            liveSettings={liveSettings}
            settingsVersion={settingsVersion}
            onEndCall={handleEndCall}
            onOrdersChanged={onOrdersChanged}
            onHandoff={onHandoff}
            onSettingsApplied={onSettingsApplied}
            onCallId={onCallId}
            onTranscriptLine={(line) => {
              if (line?.speaker === "aria") {
                setError({ code: "", message: "" });
              }
              if (onTranscriptLine) onTranscriptLine(line);
            }}
            onCallFinalized={onCallFinalized}
            onCallError={(ev) =>
              setError({
                code: ev.code || "PROVIDER_DOWN",
                message: ev.message || "AI provider error occurred.",
              })
            }
          />
        </LiveKitRoom>
      )}
    </section>
  );
}
