/** Base URL of the FastAPI backend. Overridable per environment (e.g. the ngrok tunnel). */
export function apiBaseUrl(env: Record<string, string | undefined> = process.env): string {
  const raw = env.NEXT_PUBLIC_API_BASE_URL?.trim();
  const url = raw && raw.length > 0 ? raw : "http://localhost:8000";
  return url.replace(/\/+$/, "");
}
