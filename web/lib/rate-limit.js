// Simple sliding-window in-memory IP rate limiter for Next.js API routes.

const buckets = new Map();

export function getClientIp(request) {
  const forwarded = request.headers.get("x-forwarded-for");
  if (forwarded) {
    return forwarded.split(",")[0].trim();
  }
  return request.headers.get("x-real-ip") || "local";
}

export function checkRateLimit(request, { key = "default", limit = 15, windowMs = 60_000 } = {}) {
  const ip = getClientIp(request);
  const bucketKey = `${key}:${ip}`;
  const now = Date.now();
  const cutoff = now - windowMs;

  const recent = (buckets.get(bucketKey) || []).filter((ts) => ts > cutoff);
  if (recent.length >= limit) {
    const oldest = recent[0];
    const retryAfterSec = Math.max(1, Math.ceil((oldest + windowMs - now) / 1000));
    buckets.set(bucketKey, recent);
    return { allowed: false, retryAfterSec };
  }

  recent.push(now);
  if (buckets.size > 500) {
    buckets.clear();
  }
  buckets.set(bucketKey, recent);
  return { allowed: true, retryAfterSec: 0 };
}
