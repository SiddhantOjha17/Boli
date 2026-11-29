/** Decode a base64 string into bytes. */
export function base64ToBytes(base64: string): Uint8Array {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

export function base64ToBlob(base64: string, type: string): Blob {
  return new Blob([base64ToBytes(base64) as BlobPart], { type });
}

/**
 * Plays the assistant's spoken replies, clip after clip, through ONE audio element.
 *
 * Phones only allow audio after a tap, and only on an element that a tap has "unlocked". The app
 * calls `unlock()` from the first tap (choosing a language); the same element then plays every
 * later reply, so no further taps are needed.
 */
export class ReplyPlayer {
  private audio: HTMLAudioElement | null = null;

  constructor(private readonly options: { sound: boolean } = { sound: true }) {}
  private token = 0;

  /** Created on first use, so constructing a player is safe during server rendering. */
  private get element(): HTMLAudioElement {
    this.audio ??= new Audio();
    return this.audio;
  }

  /** Call from a user gesture. Plays a silent instant so later playback is permitted. */
  async unlock(): Promise<void> {
    // 0.1 s of silence as a tiny WAV
    const header = "UklGRiQAAABXQVZFZm10IBAAAAABAAEAgD4AAAB9AAACABAAZGF0YQAAAAA=";
    this.element.src = `data:audio/wav;base64,${header}`;
    try {
      await this.element.play();
    } catch {
      // not allowed yet; the next gesture will unlock it
    }
  }

  /** Play clips in order. Resolves when finished, or early if `stop()` was called. */
  async play(clipsBase64: string[]): Promise<void> {
    const mine = ++this.token;
    if (!this.options.sound) return;
    for (const clip of clipsBase64) {
      if (this.token !== mine) return;
      const url = URL.createObjectURL(base64ToBlob(clip, "audio/wav"));
      try {
        await this.playOne(url, mine);
      } finally {
        URL.revokeObjectURL(url);
      }
    }
  }

  private playOne(url: string, mine: number): Promise<void> {
    return new Promise((resolve) => {
      const el = this.element;
      const done = () => {
        el.removeEventListener("ended", done);
        el.removeEventListener("error", done);
        resolve();
      };
      el.addEventListener("ended", done);
      el.addEventListener("error", done);
      el.src = url;
      el.play().catch(done);
      // if stop() is called, `pause` below ends the wait via the token check on the next loop
      const watcher = setInterval(() => {
        if (this.token !== mine) {
          clearInterval(watcher);
          done();
        }
      }, 100);
      el.addEventListener("ended", () => clearInterval(watcher), { once: true });
      el.addEventListener("error", () => clearInterval(watcher), { once: true });
    });
  }

  stop(): void {
    this.token++;
    this.audio?.pause();
  }
}
