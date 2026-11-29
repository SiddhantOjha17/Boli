import { defineConfig, devices } from "@playwright/test";

// E2E runs against the real backend and real services (no mocks). Started in M6.8.
export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    launchOptions: {
      args: [
        "--use-fake-ui-for-media-stream",
        "--use-fake-device-for-media-stream",
        ...(process.env.E2E_FAKE_AUDIO
          ? [`--use-file-for-fake-audio-capture=${process.env.E2E_FAKE_AUDIO}`]
          : []),
      ],
    },
  },
  projects: [{ name: "mobile", use: { ...devices["Pixel 7"] } }],
});
