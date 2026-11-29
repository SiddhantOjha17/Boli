/**
 * End-of-speech detection from audio energy. Pure state machine: feed it frames, it says when the
 * user has finished talking. Tuned for a person answering a short question on a phone.
 */

export interface EndpointOptions {
  /** RMS level (0..1) above which a frame counts as speech. */
  speechThreshold: number;
  /** How long the user must stay quiet after speaking before we call it done. */
  silenceMs: number;
  /** Give up if nothing is said at all for this long. */
  noSpeechTimeoutMs: number;
  /** Hard cap on one answer. */
  maxMs: number;
  /** Speech shorter than this is treated as a cough or click, not an answer. */
  minSpeechMs: number;
}

export const DEFAULT_ENDPOINT_OPTIONS: EndpointOptions = {
  speechThreshold: 0.015,
  silenceMs: 1200,
  noSpeechTimeoutMs: 8000,
  maxMs: 25_000,
  minSpeechMs: 250,
};

export type EndpointState = "waiting" | "speaking" | "done";
export type EndpointReason = "silence" | "no-speech" | "max-length";

export function rms(frame: Float32Array): number {
  if (frame.length === 0) return 0;
  let sum = 0;
  for (let i = 0; i < frame.length; i++) sum += frame[i] * frame[i];
  return Math.sqrt(sum / frame.length);
}

export class EndpointDetector {
  private elapsedMs = 0;
  private speechMs = 0;
  private silenceMs = 0;
  private _state: EndpointState = "waiting";
  private _reason: EndpointReason | null = null;

  constructor(private readonly options: EndpointOptions = DEFAULT_ENDPOINT_OPTIONS) {}

  get state(): EndpointState {
    return this._state;
  }

  /** Why we finished; null until `state` is "done". */
  get reason(): EndpointReason | null {
    return this._reason;
  }

  /** True once real speech (not a click) has been heard. */
  get heardSpeech(): boolean {
    return this.speechMs >= this.options.minSpeechMs;
  }

  /** Feed one frame of `frameMs` milliseconds with the given RMS level. Returns the new state. */
  push(level: number, frameMs: number): EndpointState {
    if (this._state === "done") return this._state;
    this.elapsedMs += frameMs;

    if (level >= this.options.speechThreshold) {
      this.speechMs += frameMs;
      this.silenceMs = 0;
      if (this.heardSpeech) this._state = "speaking";
    } else if (this._state === "speaking") {
      this.silenceMs += frameMs;
    }

    if (this._state === "speaking" && this.silenceMs >= this.options.silenceMs) {
      return this.finish("silence");
    }
    if (this._state === "waiting" && this.elapsedMs >= this.options.noSpeechTimeoutMs) {
      return this.finish("no-speech");
    }
    if (this.elapsedMs >= this.options.maxMs) return this.finish("max-length");
    return this._state;
  }

  private finish(reason: EndpointReason): EndpointState {
    this._state = "done";
    this._reason = reason;
    return this._state;
  }
}
