# Boli web app (Next.js). Build context: apps/web (docker compose does this).
FROM node:22-slim

RUN corepack enable && corepack prepare pnpm@11.10.0 --activate
WORKDIR /app

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .

# Next.js bakes the /api proxy target into the build, so the backend address is a build argument.
ARG BACKEND_URL=http://api:8000
ENV BACKEND_URL=$BACKEND_URL NEXT_TELEMETRY_DISABLED=1
RUN pnpm build

ENV NODE_ENV=production
EXPOSE 3000
CMD ["pnpm", "start", "--port", "3000", "--hostname", "0.0.0.0"]
