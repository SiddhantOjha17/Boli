import { describe, expect, it } from "vitest";
import { DEFAULT_ENDPOINT_OPTIONS, EndpointDetector, rms } from "./endpoint";

const FRAME = 100; // ms
const LOUD = 0.2;
const QUIET = 0.001;

function feed(detector: EndpointDetector, level: number, ms: number) {
  for (let t = 0; t < ms; t += FRAME) detector.push(level, FRAME);
}

describe("rms", () => {
  it("is zero for silence and empty input", () => {
    expect(rms(new Float32Array(100))).toBe(0);
    expect(rms(new Float32Array(0))).toBe(0);
  });

  it("matches the analytic value for a constant signal", () => {
    expect(rms(new Float32Array(50).fill(0.5))).toBeCloseTo(0.5);
  });
});

describe("EndpointDetector", () => {
  it("finishes after speech followed by enough silence", () => {
    const d = new EndpointDetector();
    feed(d, QUIET, 500);
    expect(d.state).toBe("waiting");
    feed(d, LOUD, 1000);
    expect(d.state).toBe("speaking");
    feed(d, QUIET, DEFAULT_ENDPOINT_OPTIONS.silenceMs);
    expect(d.state).toBe("done");
    expect(d.reason).toBe("silence");
  });

  it("does not finish on a short pause inside an answer", () => {
    const d = new EndpointDetector();
    feed(d, LOUD, 800);
    feed(d, QUIET, 600);
    feed(d, LOUD, 800);
    expect(d.state).toBe("speaking");
  });

  it("ignores a click shorter than the minimum speech length", () => {
    const d = new EndpointDetector();
    d.push(LOUD, 100);
    expect(d.heardSpeech).toBe(false);
    expect(d.state).toBe("waiting");
  });

  it("gives up when nothing is said", () => {
    const d = new EndpointDetector();
    feed(d, QUIET, DEFAULT_ENDPOINT_OPTIONS.noSpeechTimeoutMs);
    expect(d.state).toBe("done");
    expect(d.reason).toBe("no-speech");
  });

  it("stops at the maximum length even if the user keeps talking", () => {
    const d = new EndpointDetector();
    feed(d, LOUD, DEFAULT_ENDPOINT_OPTIONS.maxMs);
    expect(d.state).toBe("done");
    expect(d.reason).toBe("max-length");
  });

  it("stays done once finished", () => {
    const d = new EndpointDetector();
    feed(d, QUIET, DEFAULT_ENDPOINT_OPTIONS.noSpeechTimeoutMs);
    d.push(LOUD, FRAME);
    expect(d.reason).toBe("no-speech");
  });
});
