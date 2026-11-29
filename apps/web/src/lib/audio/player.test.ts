import { describe, expect, it } from "vitest";
import { base64ToBlob, base64ToBytes } from "./player";

describe("base64 helpers", () => {
  it("decodes bytes exactly", () => {
    const original = new Uint8Array([0, 1, 2, 250, 251, 255]);
    const encoded = btoa(String.fromCharCode(...original));
    expect(Array.from(base64ToBytes(encoded))).toEqual(Array.from(original));
  });

  it("decodes a WAV header", () => {
    const wavStart = btoa("RIFF....WAVE");
    expect(new TextDecoder().decode(base64ToBytes(wavStart).slice(0, 4))).toBe("RIFF");
  });

  it("makes a blob of the right type and size", () => {
    const blob = base64ToBlob(btoa("hello"), "audio/wav");
    expect(blob.type).toBe("audio/wav");
    expect(blob.size).toBe(5);
  });

  it("rejects text that is not base64", () => {
    expect(() => base64ToBytes("not base64 !!")).toThrow();
  });
});
