# Boli web app

The Next.js front end for Boli (see the repository README). It talks to the API through the
same-origin `/api` path, which `next.config.ts` forwards to the FastAPI server.

```bash
pnpm install
pnpm dev          # http://localhost:3000 (start the API too: make dev-api)
pnpm test         # unit tests
pnpm test:e2e     # browser tests against the real backend
```
