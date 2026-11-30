import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

// Browser tests run against the REAL backend (no mocks): they need the API keys in the repo-root
// .env. They always run with ?sound=0, which also tells the server not to make speech, so they do
// not spend text-to-speech credits. Start with `make test-e2e`.
const repo = path.resolve(__dirname, "../..");

export default defineConfig({
  testDir: "./e2e",
  timeout: 360_000,
  expect: { timeout: 60_000 },
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    ...devices["Pixel 7"],
  },
  projects: [{ name: "mobile-chrome", use: {} }],
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : [
        {
          command: "uv run uvicorn boli.api.app:app --port 8000",
          cwd: path.join(repo, "apps/api"),
          url: "http://localhost:8000/health",
          reuseExistingServer: true,
          timeout: 120_000,
        },
        {
          command: "pnpm dev --port 3000",
          cwd: __dirname,
          url: "http://localhost:3000",
          reuseExistingServer: true,
          timeout: 120_000,
        },
      ],
});
