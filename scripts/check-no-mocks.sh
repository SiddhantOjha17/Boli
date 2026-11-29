#!/usr/bin/env bash
# Fails if test code uses mocking. Project rule: no mocks, fakes or record/replay.
set -euo pipefail
cd "$(dirname "$0")/.."

pattern='unittest\.mock|from unittest import mock|pytest_mock|mocker|monkeypatch|MagicMock|AsyncMock|vi\.mock|vi\.fn|vi\.spyOn|jest\.mock|respx|responses\.|vcr|cassette'

hits=$(grep -rnE "$pattern" \
  apps/api/tests apps/web/src apps/web/e2e \
  --include='*.py' --include='*.ts' --include='*.tsx' 2>/dev/null || true)

if [ -n "$hits" ]; then
  echo "Mocking is not allowed in this repo (see docs/IMPLEMENTATION_PLAN.md section 6):"
  echo "$hits"
  exit 1
fi
echo "no-mocks: ok"
