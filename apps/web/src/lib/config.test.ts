import { describe, expect, it } from "vitest";
import { apiBaseUrl } from "./config";

describe("apiBaseUrl", () => {
  it("defaults to the local backend", () => {
    expect(apiBaseUrl({})).toBe("http://localhost:8000");
  });

  it("uses the configured URL and strips trailing slashes", () => {
    expect(apiBaseUrl({ NEXT_PUBLIC_API_BASE_URL: "https://x.ngrok.app//" })).toBe(
      "https://x.ngrok.app",
    );
  });

  it("treats a blank value as unset", () => {
    expect(apiBaseUrl({ NEXT_PUBLIC_API_BASE_URL: "  " })).toBe("http://localhost:8000");
  });
});
