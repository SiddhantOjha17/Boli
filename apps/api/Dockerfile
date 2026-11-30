# Boli backend. Build from the repository root: docker build -f apps/api/Dockerfile .
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

# The app finds its fixtures and data directory relative to the repository root, so the same
# layout is kept here: /app/apps/api, /app/fixtures.
WORKDIR /app/apps/api

# Dependencies first, so editing code does not reinstall them.
COPY apps/api/pyproject.toml apps/api/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY apps/api/src ./src
COPY fixtures /app/fixtures
RUN uv sync --frozen --no-dev

# Runs as a normal user; the narration and form caches are kept in var/ (a volume in compose).
RUN useradd --create-home boli && mkdir -p var && chown -R boli /app/apps/api/var
USER boli

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 \
  CMD ["/app/apps/api/.venv/bin/python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

CMD ["/app/apps/api/.venv/bin/uvicorn", "boli.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
