import {
  DEFAULT_ENDPOINT_OPTIONS,
  EndpointDetector,
  type EndpointOptions,
  type EndpointReason,
  rms,
} from "./endpoint";
import { encodeWav, floatToPcm16, resampleTo16k } from "./wav";

export interface RecordingResult {
  /** 16 kHz mono 16-bit PCM WAV, ready to send to the backend. */
  wav: Uint8Array;
  /** Why recording ended; "stopped" means the caller stopped it. */
  reason: EndpointReason | "stopped";
  /** False when no real speech was detected (silence or noise only). */
  heardSpeech: boolean;
  durationMs: number;
}

export interface RecorderOptions {
  endpoint?: EndpointOptions;
  /** Called about 12 times a second with the current input level (0..1) for a level meter. */
  onLevel?: (level: number) => void;
}

/**
 * Records one spoken answer from the microphone and ends it automatically when the person stops
 * talking. Must be started from a user gesture (a tap) so phones allow microphone and audio.
 */
export class AnswerRecorder {
  readonly result: Promise<RecordingResult>;
  private finish!: (reason: EndpointReason | "stopped") => void;

  private constructor(
    private readonly context: AudioContext,
    private readonly stream: MediaStream,
    private readonly node: AudioWorkletNode,
    private readonly detector: EndpointDetector,
    private readonly chunks: Float32Array[],
    private readonly startedAt: number,
  ) {
    this.result = new Promise<RecordingResult>((resolve) => {
      this.finish = (reason) => {
        void this.teardown().then(() => resolve(this.assemble(reason)));
      };
    });
  }

  static async start(options: RecorderOptions = {}): Promise<AnswerRecorder> {
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error("This browser cannot access the microphone (HTTPS is required).");
    }
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
    });
    const context = new AudioContext();
    await context.audioWorklet.addModule("/pcm-capture.worklet.js");
    const source = context.createMediaStreamSource(stream);
    const node = new AudioWorkletNode(context, "pcm-capture");
    source.connect(node);

    const detector = new EndpointDetector(options.endpoint ?? DEFAULT_ENDPOINT_OPTIONS);
    const chunks: Float32Array[] = [];
    const recorder = new AnswerRecorder(context, stream, node, detector, chunks, performance.now());

    node.port.onmessage = (event: MessageEvent<Float32Array>) => {
      const frame = event.data;
      chunks.push(frame);
      const level = rms(frame);
      options.onLevel?.(level);
      const state = detector.push(level, (frame.length / context.sampleRate) * 1000);
      if (state === "done" && detector.reason) recorder.finish(detector.reason);
    };
    return recorder;
  }

  /** Stop now (e.g. the person tapped the mic button again). */
  stop(): void {
    this.finish("stopped");
  }

  private async teardown(): Promise<void> {
    this.node.port.onmessage = null;
    this.node.disconnect();
    for (const track of this.stream.getTracks()) track.stop();
    await this.context.close();
  }

  private assemble(reason: EndpointReason | "stopped"): RecordingResult {
    const total = this.chunks.reduce((n, c) => n + c.length, 0);
    const merged = new Float32Array(total);
    let offset = 0;
    for (const chunk of this.chunks) {
      merged.set(chunk, offset);
      offset += chunk.length;
    }
    const pcm = floatToPcm16(resampleTo16k(merged, this.context.sampleRate));
    return {
      wav: encodeWav(pcm),
      reason,
      heardSpeech: this.detector.heardSpeech,
      durationMs: performance.now() - this.startedAt,
    };
  }
}
