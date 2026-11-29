import { describe, expect, it } from "vitest";
import { apiBaseUrl } from "./config";

describe("apiBaseUrl", () => {
  it("defaults to the same-origin proxy path", () => {
    expect(apiBaseUrl({})).toBe("/api");
  });

  it("uses the configured URL and strips trailing slashes", () => {
    expect(apiBaseUrl({ NEXT_PUBLIC_API_BASE_URL: "https://x.example.com//" })).toBe(
      "https://x.example.com",
    );
  });

  it("treats a blank value as unset", () => {
    expect(apiBaseUrl({ NEXT_PUBLIC_API_BASE_URL: "  " })).toBe("/api");
  });
});
