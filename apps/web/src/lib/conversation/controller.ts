import { Api, ApiError, type Reply } from "../api/client";
import { ReplyPlayer } from "../audio/player";
import { AnswerRecorder } from "../audio/recorder";
import { initialState, screenFor, shouldAutoListen, type Action, type State } from "./state";

export function messageFor(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 0) return "No connection to the server. Check the internet and try again.";
    return error.message;
  }
  if (error instanceof DOMException && error.name === "NotAllowedError") {
    return "The microphone is blocked. Allow the microphone for this page and try again.";
  }
  if (error instanceof DOMException && error.name === "NotFoundError") {
    return "No microphone found on this device.";
  }
  return "Something went wrong. Please try again.";
}

/**
 * Runs the voice loop: speak the reply, listen, send what was heard, repeat.
 *
 * It owns the audio player and recorder and reports through `dispatch`, so React components stay
 * plain views of `State`. `getState` is read at run time because the loop outlives any render.
 */
export class ConversationController {
  private recorder: AnswerRecorder | null = null;
  private silentStreak = 0;
  private latest: State = initialState;

  constructor(
    private readonly api: Api,
    private readonly player: ReplyPlayer,
    private readonly dispatch: (action: Action) => void,
    private readonly setLevel: (level: number) => void,
    private readonly options: { autoListen: boolean } = { autoListen: true },
  ) {}

  /** Keep the controller's view of the UI state current; the voice loop outlives any render. */
  sync(state: State): void {
    this.latest = state;
  }

  private getState(): State {
    return this.latest;
  }

  private fail(error: unknown): void {
    if (error instanceof ApiError && error.sessionLost) {
      this.dispatch({ type: "reset", message: "That session ended. Please start again." });
      return;
    }
    this.dispatch({ type: "failed", message: messageFor(error) });
  }

  private async deliver(reply: Reply, sessionId: string): Promise<void> {
    this.silentStreak = 0;
    this.dispatch({ type: "replied", reply });
    await this.player.play(reply.audio_base64);
    // Decide from the reply itself, not from `latest`: React may not have re-rendered yet, and a
    // stale screen would silently stop the microphone from starting.
    const next = {
      ...this.latest,
      screen: screenFor(reply.phase),
      silentStreak: this.silentStreak,
    };
    if (this.options.autoListen && reply.phase !== "done" && shouldAutoListen(next)) {
      await this.listen(sessionId);
    } else {
      this.dispatch({ type: "status", status: "idle" });
    }
  }

  private async listen(sessionId: string): Promise<void> {
    if (this.recorder) return;
    try {
      this.dispatch({ type: "status", status: "listening" });
      const active = await AnswerRecorder.start({ onLevel: this.setLevel });
      this.recorder = active;
      const result = await active.result;
      this.recorder = null;
      this.setLevel(0);
      if (!result.heardSpeech) {
        this.silentStreak += 1;
        this.dispatch({ type: "silence" });
        return;
      }
      this.dispatch({ type: "status", status: "thinking" });
      await this.deliver(await this.api.hear(sessionId, result.wav), sessionId);
    } catch (error) {
      this.recorder = null;
      this.setLevel(0);
      this.fail(error);
    }
  }

  private async run(sessionId: string, call: () => Promise<Reply>): Promise<void> {
    try {
      this.dispatch({ type: "status", status: "thinking" });
      await this.deliver(await call(), sessionId);
    } catch (error) {
      this.fail(error);
    }
  }

  async chooseLanguage(languageId: string): Promise<void> {
    await this.player.unlock(); // inside the tap, so the phone allows spoken replies
    try {
      this.dispatch({ type: "status", status: "thinking" });
      const started = await this.api.start(languageId);
      this.dispatch({
        type: "started",
        languageId,
        sessionId: started.session_id,
        reply: started.reply,
      });
      await this.deliver(started.reply, started.session_id);
    } catch (error) {
      this.fail(error);
    }
  }

  async toggleMic(): Promise<void> {
    const { sessionId, status } = this.getState();
    if (!sessionId) return;
    await this.player.unlock();
    if (status === "listening") {
      this.recorder?.stop(); // ends the recording; `listen` then sends it
      return;
    }
    this.player.stop();
    await this.listen(sessionId);
  }

  async sendText(text: string): Promise<void> {
    const { sessionId } = this.getState();
    const trimmed = text.trim();
    if (!sessionId || !trimmed) return;
    this.player.stop();
    await this.run(sessionId, () => this.api.say(sessionId, trimmed));
  }

  async uploadForm(file: Blob): Promise<void> {
    const { sessionId } = this.getState();
    if (!sessionId) return;
    this.player.stop();
    await this.run(sessionId, () => this.api.upload(sessionId, file));
  }

  async chooseForm(formId: string): Promise<void> {
    const { sessionId } = this.getState();
    if (!sessionId) return;
    this.player.stop();
    await this.run(sessionId, () => this.api.chooseForm(sessionId, formId));
  }

  async replay(): Promise<void> {
    const reply = this.getState().reply;
    if (!reply) return;
    await this.player.unlock();
    this.player.stop();
    this.dispatch({ type: "status", status: "speaking" });
    await this.player.play(reply.audio_base64);
    this.dispatch({ type: "status", status: "idle" });
  }

  dismissError(): void {
    this.dispatch({ type: "dismissed" });
  }

  async restart(): Promise<void> {
    this.player.stop();
    this.recorder?.stop();
    const { sessionId } = this.getState();
    if (sessionId) await this.api.end(sessionId).catch(() => undefined);
    this.dispatch({ type: "reset" });
  }

  /** Called when the page is closed or the component unmounts. */
  dispose(): void {
    this.player.stop();
    this.recorder?.stop();
  }
}
