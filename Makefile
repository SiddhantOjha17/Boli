.PHONY: help install check test test-live test-wispr dev-api dev-web lint typecheck no-mocks api-types test-e2e demo

help:
	@echo "make install    install api + web dependencies"
	@echo "make check      lint, typecheck, unit+integration tests (what CI runs)"
	@echo "make test       unit + integration tests only"
	@echo "make test-live  tests that call real Sarvam / Claude (needs .env, costs money)"
	@echo "make test-wispr tests that call real Wispr (needs WISPR_API_KEY)"
	@echo "make dev-api    run the FastAPI backend on :8000"
	@echo "make dev-web    run the Next.js app on :3000"

install:
	cd apps/api && uv sync
	cd apps/web && pnpm install

lint:
	cd apps/api && uv run ruff check . && uv run ruff format --check .
	cd apps/web && pnpm lint && pnpm format:check

typecheck:
	cd apps/api && uv run pyright
	cd apps/web && pnpm typecheck

test:
	cd apps/api && uv run pytest
	cd apps/web && pnpm test

# The project rule is: no mocks, fakes or record/replay. See docs/IMPLEMENTATION_PLAN.md section 6.
no-mocks:
	@scripts/check-no-mocks.sh

check: no-mocks lint typecheck test

test-live:
	cd apps/api && uv run pytest -m live -o addopts="-ra --strict-markers" tests/live

test-wispr:
	cd apps/api && uv run pytest -m wispr -o addopts="-ra --strict-markers" tests/live

dev-api:
	cd apps/api && uv run uvicorn sunke.api.app:app --reload --port 8000

dev-web:
	cd apps/web && pnpm dev

# Regenerate the web app's API types from the backend (run after changing api/schemas.py or routes).
api-types:
	cd apps/api && uv run python scripts/dump_openapi.py
	cd apps/web && pnpm gen:api

# Browser tests against the real backend and services (needs .env; costs a little money).
test-e2e:
	cd apps/api && uv run python scripts/make_e2e_audio.py
	cd apps/web && pnpm test:e2e

# Run everything and print a public HTTPS URL to open on a phone (needs ngrok set up).
demo:
	scripts/demo.sh
