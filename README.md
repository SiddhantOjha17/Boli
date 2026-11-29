# SunKe

A voice assistant that fills any government form through a conversation in your own Indian
language, then reads it back so you can check it before you sign.

- Product plan: [docs/Know What You Sign hackathon plan.md](docs/Know%20What%20You%20Sign%20hackathon%20plan.md)
- Implementation plan: [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md)
- Status: [docs/STATUS.md](docs/STATUS.md)

## Setup

```bash
cp .env.example .env        # then fill in SARVAM_API_KEY and ANTHROPIC_API_KEY
make install
git config core.hooksPath .githooks
make check                  # lint, typecheck, unit + integration tests, no-mocks rule
```

## Everyday commands

| Command | What it does |
| --- | --- |
| `make dev-api` / `make dev-web` | Run backend on :8000 / web app on :3000 |
| `make check` | What CI runs |
| `make test-live` | Tests against the real Sarvam and Claude APIs (costs money) |
| `make test-wispr` | Tests against the real Wispr API (needs `WISPR_API_KEY`) |
| `cd apps/api && uv run python scripts/smoke.py` | Live smoke check of every external service |

## Rules

- No mocks, fakes or record/replay in tests. See section 6 of the implementation plan.
- Secrets live only in `.env`, which is never committed.
