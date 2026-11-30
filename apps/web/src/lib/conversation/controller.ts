import { Api, ApiError, type Reply } from "../api/client";
import { ReplyPlayer } from "../audio/player";
import { initialState, type Action, type State } from "./state";

export function messageFor(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 0) return "No connection to the server. Check the internet and try again.";
    return error.message;
  }
  return "Something went wrong. Please try again.";
}

/**
 * Runs the conversation: send what the person typed or dictated, show and speak the reply, keep
 * the form layout current. It owns the audio player and reports through `dispatch`, so React
 * components stay plain views of `State`.
 */
export class ConversationController {
  private latest: State = initialState;

  constructor(
    readonly api: Api,
    private readonly player: ReplyPlayer,
    private readonly dispatch: (action: Action) => void,
  ) {}

  /** Keep the controller's view of the UI state current; calls outlive any render. */
  sync(state: State): void {
    this.latest = state;
  }

  private fail(error: unknown): void {
    if (error instanceof ApiError && error.sessionLost) {
      this.dispatch({ type: "reset", message: "That session ended. Please start again." });
      return;
    }
    this.dispatch({ type: "failed", message: messageFor(error) });
  }

  /** Show a reply, refresh the form layout, then speak it. */
  private async deliver(reply: Reply, sessionId: string): Promise<void> {
    this.dispatch({ type: "replied", reply });
    if (reply.phase !== "choosing_form" && reply.phase !== "done") {
      void this.api
        .layout(sessionId)
        .then((layout) => this.dispatch({ type: "layout", layout }))
        .catch(() => undefined); // the form picture is a help, never a blocker
    }
    await this.player.play(reply.audio_base64);
    this.dispatch({ type: "status", status: "idle" });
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

  async sendText(text: string): Promise<void> {
    const { sessionId } = this.latest;
    const trimmed = text.trim();
    if (!sessionId || !trimmed) return;
    await this.player.unlock();
    this.player.stop();
    await this.run(sessionId, () => this.api.say(sessionId, trimmed));
  }

  async uploadForm(file: Blob): Promise<void> {
    const { sessionId } = this.latest;
    if (!sessionId) return;
    this.player.stop();
    await this.run(sessionId, () => this.api.upload(sessionId, file));
  }

  async chooseForm(formId: string): Promise<void> {
    const { sessionId } = this.latest;
    if (!sessionId) return;
    this.player.stop();
    await this.run(sessionId, () => this.api.chooseForm(sessionId, formId));
  }

  async changeField(fieldId: string): Promise<void> {
    const { sessionId } = this.latest;
    if (!sessionId) return;
    this.player.stop();
    await this.run(sessionId, () => this.api.change(sessionId, fieldId));
  }

  async replay(): Promise<void> {
    const reply = this.latest.reply;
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
    const { sessionId } = this.latest;
    if (sessionId) await this.api.end(sessionId).catch(() => undefined);
    this.dispatch({ type: "reset" });
  }

  /** Called when the component unmounts. */
  dispose(): void {
    this.player.stop();
  }
}
