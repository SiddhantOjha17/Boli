/** Audio helpers for the one format the whole system uses: 16 kHz mono 16-bit PCM WAV. */

export const TARGET_SAMPLE_RATE = 16_000;

/** Convert float samples in [-1, 1] to 16-bit PCM, clipping anything outside the range. */
export function floatToPcm16(samples: Float32Array): Int16Array {
  const out = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i++) {
    const clipped = Math.max(-1, Math.min(1, samples[i]));
    out[i] = clipped < 0 ? Math.round(clipped * 0x8000) : Math.round(clipped * 0x7fff);
  }
  return out;
}

/**
 * Resample to 16 kHz. Averages the input samples that fall inside each output sample's window,
 * which low-passes before decimating (so speech does not alias) and is exact for 48 kHz -> 16 kHz.
 */
export function resampleTo16k(samples: Float32Array, inputRate: number): Float32Array {
  if (inputRate <= 0) throw new RangeError("inputRate must be positive");
  if (inputRate === TARGET_SAMPLE_RATE) return samples;
  if (inputRate < TARGET_SAMPLE_RATE) return upsample(samples, inputRate);

  const ratio = inputRate / TARGET_SAMPLE_RATE;
  const outLength = Math.floor(samples.length / ratio);
  const out = new Float32Array(outLength);
  for (let i = 0; i < outLength; i++) {
    const start = i * ratio;
    const end = Math.min((i + 1) * ratio, samples.length);
    let sum = 0;
    let weight = 0;
    for (let j = Math.floor(start); j < Math.ceil(end); j++) {
      const overlap = Math.min(j + 1, end) - Math.max(j, start);
      sum += samples[j] * overlap;
      weight += overlap;
    }
    out[i] = weight > 0 ? sum / weight : 0;
  }
  return out;
}

function upsample(samples: Float32Array, inputRate: number): Float32Array {
  const ratio = inputRate / TARGET_SAMPLE_RATE;
  const outLength = Math.floor(samples.length / ratio);
  const out = new Float32Array(outLength);
  for (let i = 0; i < outLength; i++) {
    const pos = i * ratio;
    const lo = Math.floor(pos);
    const hi = Math.min(lo + 1, samples.length - 1);
    const frac = pos - lo;
    out[i] = samples[lo] * (1 - frac) + samples[hi] * frac;
  }
  return out;
}

/** Wrap 16-bit mono PCM in a WAV container. */
export function encodeWav(pcm: Int16Array, sampleRate = TARGET_SAMPLE_RATE): Uint8Array {
  const dataBytes = pcm.length * 2;
  const buffer = new ArrayBuffer(44 + dataBytes);
  const view = new DataView(buffer);
  const writeTag = (offset: number, tag: string) => {
    for (let i = 0; i < tag.length; i++) view.setUint8(offset + i, tag.charCodeAt(i));
  };

  writeTag(0, "RIFF");
  view.setUint32(4, 36 + dataBytes, true);
  writeTag(8, "WAVE");
  writeTag(12, "fmt ");
  view.setUint32(16, 16, true); // fmt chunk size
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true); // byte rate
  view.setUint16(32, 2, true); // block align
  view.setUint16(34, 16, true); // bits per sample
  writeTag(36, "data");
  view.setUint32(40, dataBytes, true);
  new Int16Array(buffer, 44, pcm.length).set(pcm);
  return new Uint8Array(buffer);
}
