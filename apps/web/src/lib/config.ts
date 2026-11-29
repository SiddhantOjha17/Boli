/**
 * Base URL of the backend. In the browser this is the same-origin `/api` path, which Next.js
 * proxies to the FastAPI server (see next.config.ts), so one tunnel and no CORS are needed.
 */
export function apiBaseUrl(env: Record<string, string | undefined> = process.env): string {
  const raw = env.NEXT_PUBLIC_API_BASE_URL?.trim();
  const url = raw && raw.length > 0 ? raw : "/api";
  return url.replace(/\/+$/, "");
}
