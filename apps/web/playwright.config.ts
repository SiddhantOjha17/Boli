import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

// Browser tests run against the REAL backend and real services (no mocks): they need the API keys
// in the repo-root .env and cost a little money. Start with `make test-e2e`.
const repo = path.resolve(__dirname, "../..");
const fakeMic = path.join(repo, "fixtures/audio/generated/e2e/need-hi.wav");

export default defineConfig({
  testDir: "./e2e",
  timeout: 360_000,
  expect: { timeout: 60_000 },
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    ...devices["Pixel 7"],
    permissions: ["microphone"],
    launchOptions: {
      args: [
        "--use-fake-ui-for-media-stream",
        "--use-fake-device-for-media-stream",
        // %noloop: play the clip once, then silence, so the end-of-speech detector fires
        `--use-file-for-fake-audio-capture=${fakeMic}%noloop`,
        "--autoplay-policy=no-user-gesture-required",
      ],
    },
  },
  projects: [{ name: "mobile-chrome", use: {} }],
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : [
        {
          command: "uv run uvicorn sunke.api.app:app --port 8000",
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
