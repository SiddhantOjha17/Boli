#!/usr/bin/env bash
# Run the whole app and expose it on one public HTTPS URL, for trying it on a phone.
# Usage: scripts/demo.sh        (Ctrl-C stops everything)
#
# Why a tunnel: it gives your phone one public HTTPS address (no Wi-Fi setup, and the phone
# keyboard with Wispr Flow works as normal).
# Heads-up: anyone who has the URL can use the app, and it spends your Sarvam/Claude credits.
set -euo pipefail
cd "$(dirname "$0")/.."

pids=()
cleanup() { kill "${pids[@]}" 2>/dev/null || true; }
trap cleanup EXIT INT TERM

(cd apps/api && uv run uvicorn boli.api.app:app --port 8000) &
pids+=($!)
(cd apps/web && pnpm exec next build >/dev/null && pnpm exec next start --port 3000) &
pids+=($!)

until curl -sf localhost:8000/health >/dev/null && curl -sf localhost:3000 >/dev/null; do sleep 1; done
ngrok http 3000 --log=stdout >/tmp/boli-ngrok.log &
pids+=($!)

for _ in $(seq 1 30); do
  url=$(curl -s localhost:4040/api/tunnels | python3 -c "import sys,json; t=json.load(sys.stdin)['tunnels']; print(t[0]['public_url'] if t else '')" 2>/dev/null || true)
  [ -n "$url" ] && break
  sleep 1
done
echo
echo "Open this on your phone:  ${url:-<ngrok did not start; see /tmp/boli-ngrok.log>}"
echo "Press Ctrl-C to stop."
wait
