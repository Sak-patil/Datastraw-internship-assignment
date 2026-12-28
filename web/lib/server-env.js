import fs from "node:fs";
import path from "node:path";

let loadedFallback = false;

/**
 * Reads the repo-root `.env` only during local development when keys are not
 * already provided via `process.env` (e.g., on Vercel). Never runs in the browser.
 */
export function ensureServerEnv() {
  if (loadedFallback) return;
  loadedFallback = true;

  if (process.env.LIVEKIT_URL && process.env.LIVEKIT_API_KEY && process.env.LIVEKIT_API_SECRET) {
    return;
  }

  const rootEnvPath = path.resolve(process.cwd(), "..", ".env");
  if (!fs.existsSync(rootEnvPath)) return;

  const lines = fs.readFileSync(rootEnvPath, "utf8").split(/\r?\n/);
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const eqIndex = line.indexOf("=");
    if (eqIndex <= 0) continue;

    const key = line.slice(0, eqIndex).trim();
    let value = line.slice(eqIndex + 1).trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }

    if (!process.env[key] && value) {
      process.env[key] = value;
    }
  }
}

export function getLiveKitConfig() {
  ensureServerEnv();
  const url = process.env.LIVEKIT_URL || process.env.NEXT_PUBLIC_LIVEKIT_URL || "";
  const apiKey = process.env.LIVEKIT_API_KEY || "";
  const apiSecret = process.env.LIVEKIT_API_SECRET || "";
  return { url: url.trim(), apiKey: apiKey.trim(), apiSecret: apiSecret.trim() };
}
