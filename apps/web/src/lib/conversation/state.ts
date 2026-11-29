import type { Phase, Reply } from "../api/client";

export type Screen = "language" | "need" | "talk" | "result";
export type Status = "idle" | "speaking" | "listening" | "thinking";

export interface State {
  screen: Screen;
  status: Status;
  languageId: string | null;
  sessionId: string | null;
  reply: Reply | null;
  /** What the person last said, as heard. */
  heard: string | null;
  error: string | null;
  /** Consecutive recordings with no speech: stop auto-listening after a couple. */
  silentStreak: number;
}

export const initialState: State = {
  screen: "language",
  status: "idle",
  languageId: null,
  sessionId: null,
  reply: null,
  heard: null,
  error: null,
  silentStreak: 0,
};

export type Action =
  | { type: "started"; languageId: string; sessionId: string; reply: Reply }
  | { type: "replied"; reply: Reply }
  | { type: "status"; status: Status }
  | { type: "silence" }
  | { type: "dismissed" }
  | { type: "failed"; message: string }
  | { type: "reset"; message?: string };

export function screenFor(phase: Phase): Screen {
  switch (phase) {
    case "choosing_form":
      return "need";
    case "done":
      return "result";
    default:
      return "talk";
  }
}

export function reducer(state: State, action: Action): State {
  switch (action.type) {
    case "started":
      return {
        ...initialState,
        languageId: action.languageId,
        sessionId: action.sessionId,
        reply: action.reply,
        screen: screenFor(action.reply.phase),
        status: "speaking",
      };
    case "replied":
      return {
        ...state,
        reply: action.reply,
        heard: action.reply.heard ?? state.heard,
        screen: screenFor(action.reply.phase),
        status: "speaking",
        error: null,
        silentStreak: 0,
      };
    case "status":
      return { ...state, status: action.status };
    case "silence":
      return { ...state, status: "idle", silentStreak: state.silentStreak + 1 };
    case "dismissed":
      return { ...state, error: null };
    case "failed":
      return { ...state, status: "idle", error: action.message };
    case "reset":
      return { ...initialState, error: action.message ?? null };
  }
}

/** Auto-listen after speaking, unless the person has been silent twice in a row. */
export function shouldAutoListen(state: State): boolean {
  return state.screen !== "language" && state.screen !== "result" && state.silentStreak < 2;
}
