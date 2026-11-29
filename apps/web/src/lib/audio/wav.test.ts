import { describe, expect, it } from "vitest";
import { encodeWav, floatToPcm16, resampleTo16k, TARGET_SAMPLE_RATE } from "./wav";

function sine(freq: number, rate: number, seconds: number): Float32Array {
  const out = new Float32Array(Math.floor(rate * seconds));
  for (let i = 0; i < out.length; i++) out[i] = 0.5 * Math.sin((2 * Math.PI * freq * i) / rate);
  return out;
}

function peakFrequency(samples: Float32Array, rate: number): number {
  // Zero-crossing estimate; good enough to prove the pitch survives resampling.
  let crossings = 0;
  for (let i = 1; i < samples.length; i++) {
    if (samples[i - 1] < 0 !== samples[i] < 0) crossings++;
  }
  return (crossings / 2) * (rate / samples.length);
}

describe("floatToPcm16", () => {
  it("maps the extremes and zero exactly", () => {
    expect(Array.from(floatToPcm16(new Float32Array([-1, 0, 1])))).toEqual([-32768, 0, 32767]);
  });

  it("clips out-of-range samples instead of wrapping", () => {
    expect(Array.from(floatToPcm16(new Float32Array([2, -2])))).toEqual([32767, -32768]);
  });
});

describe("resampleTo16k", () => {
  it("returns the input unchanged at 16 kHz", () => {
    const input = sine(440, 16_000, 0.1);
    expect(resampleTo16k(input, 16_000)).toBe(input);
  });

  it("produces one third of the samples from 48 kHz", () => {
    const out = resampleTo16k(sine(440, 48_000, 1), 48_000);
    expect(out.length).toBe(16_000);
  });

  it("handles 44.1 kHz (non-integer ratio) with the right duration", () => {
    const out = resampleTo16k(sine(440, 44_100, 1), 44_100);
    expect(Math.abs(out.length - 16_000)).toBeLessThanOrEqual(1);
  });

  it("preserves the pitch of a tone", () => {
    const out = resampleTo16k(sine(440, 48_000, 1), 48_000);
    expect(peakFrequency(out, TARGET_SAMPLE_RATE)).toBeCloseTo(440, -1);
  });

  it("removes content above the new Nyquist instead of aliasing it", () => {
    // A 15 kHz tone at 48 kHz cannot exist at 16 kHz (Nyquist 8 kHz); it should be attenuated.
    const out = resampleTo16k(sine(15_000, 48_000, 0.5), 48_000);
    const peak = Math.max(...Array.from(out, Math.abs));
    expect(peak).toBeLessThan(0.25);
  });

  it("upsamples lower rates to 16 kHz", () => {
    const out = resampleTo16k(sine(200, 8_000, 1), 8_000);
    expect(Math.abs(out.length - 16_000)).toBeLessThanOrEqual(1);
  });

  it("rejects a non-positive input rate", () => {
    expect(() => resampleTo16k(new Float32Array(10), 0)).toThrow(RangeError);
  });
});

describe("encodeWav", () => {
  const pcm = floatToPcm16(sine(440, 16_000, 0.25));
  const wav = encodeWav(pcm);
  const view = new DataView(wav.buffer);
  const tag = (offset: number) => String.fromCharCode(...wav.slice(offset, offset + 4));

  it("writes a canonical 44-byte PCM header", () => {
    expect(tag(0)).toBe("RIFF");
    expect(tag(8)).toBe("WAVE");
    expect(tag(12)).toBe("fmt ");
    expect(tag(36)).toBe("data");
    expect(view.getUint16(20, true)).toBe(1); // PCM
    expect(view.getUint16(22, true)).toBe(1); // mono
    expect(view.getUint32(24, true)).toBe(16_000);
    expect(view.getUint16(34, true)).toBe(16);
  });

  it("has consistent sizes", () => {
    expect(wav.length).toBe(44 + pcm.length * 2);
    expect(view.getUint32(4, true)).toBe(wav.length - 8);
    expect(view.getUint32(40, true)).toBe(pcm.length * 2);
  });

  it("round-trips the samples", () => {
    const back = new Int16Array(wav.buffer.slice(44));
    expect(Array.from(back)).toEqual(Array.from(pcm));
  });
});
