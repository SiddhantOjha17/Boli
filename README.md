# Boli

Fill any government form by answering a few questions in your own Indian language. Boli asks,
you answer, it writes the form and reads it back so you can check it before you sign.

You answer by typing or by dictating with the [Wispr Flow](https://wisprflow.ai) app. Boli itself
does not record audio; it speaks its questions aloud (Sarvam text-to-speech).

- Product plan: [docs/Know What You Sign hackathon plan.md](docs/Know%20What%20You%20Sign%20hackathon%20plan.md)
- Implementation plan: [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md)
- Status: [docs/STATUS.md](docs/STATUS.md)

## Run it with Docker (one command)

```bash
docker compose up --build
```

Then open <http://localhost:3000>. It starts with no keys and no `.env` file at all: the home
screen shows the app and a "key not set" notice. To use it for real, copy `.env.example` to
`.env`, fill in `SARVAM_API_KEY` and `ANTHROPIC_API_KEY`, and run the same command again.
(Docker builds download fonts and packages, so the first build needs the internet.)

## Setup without Docker

```bash
cp .env.example .env        # then fill in SARVAM_API_KEY and ANTHROPIC_API_KEY
make install
git config core.hooksPath .githooks
make check                  # lint, typecheck, unit + integration tests, no-mocks rule
```

## Answering with Wispr Flow

1. Install Wispr Flow on your laptop, or enable its keyboard on your phone, and choose your
   language inside Wispr.
2. Open Boli. The answer box is focused after every question, so you can start dictating at once
   (use your Wispr shortcut on a laptop; tap the Wispr mic on the phone keyboard).
3. Read what Wispr typed, fix it if needed, then press **Enter** (or the Send button). Shift+Enter
   starts a new line. Nothing is sent until you press Enter.

If the form you need is not in Boli's list, say its name ("Atal Pension Yojana registration form"):
Boli looks for the official PDF online, reads it, and asks you its questions. You can also
photograph or upload your own copy.

Add `?sound=0` to the address to turn off Boli's spoken questions (quiet places, or to save
text-to-speech credits).

## Branches

- `main`: Boli, typed or Wispr-dictated answers.
- `sarvam-stt`: the earlier version called SunKe, which recorded your voice in the browser and
  transcribed it with Sarvam. Kept as it was.

## Everyday commands

| Command | What it does |
| --- | --- |
| `make dev-api` / `make dev-web` | Run backend on :8000 / web app on :3000 |
| `make check` | What CI runs |
| `make test-live` | Tests against the real Sarvam and Claude APIs (costs money) |
| `make test-e2e` | Browser tests against the real backend (no speech is generated) |
| `cd apps/api && uv run python scripts/smoke.py` | Live smoke check of every external service |

## Rules

- No mocks, fakes or record/replay in tests. See section 6 of the implementation plan.
- Secrets live only in `.env`, which is never committed.
