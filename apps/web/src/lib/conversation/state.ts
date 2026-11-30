import type { Layout, Phase, Reply } from "../api/client";

export type Screen = "home" | "need" | "workspace" | "result";
export type Status = "idle" | "speaking" | "thinking";

export interface State {
  screen: Screen;
  status: Status;
  languageId: string | null;
  sessionId: string | null;
  reply: Reply | null;
  /** Where each field sits on the form and how far along the person is. */
  layout: Layout | null;
  error: string | null;
}

export const initialState: State = {
  screen: "home",
  status: "idle",
  languageId: null,
  sessionId: null,
  reply: null,
  layout: null,
  error: null,
};

export type Action =
  | { type: "started"; languageId: string; sessionId: string; reply: Reply }
  | { type: "replied"; reply: Reply }
  | { type: "layout"; layout: Layout }
  | { type: "status"; status: Status }
  | { type: "failed"; message: string }
  | { type: "dismissed" }
  | { type: "reset"; message?: string };

export function screenFor(phase: Phase): Screen {
  switch (phase) {
    case "choosing_form":
      return "need";
    case "done":
      return "result";
    default:
      return "workspace";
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
        screen: screenFor(action.reply.phase),
        status: "speaking",
        error: null,
      };
    case "layout":
      return { ...state, layout: action.layout };
    case "status":
      return { ...state, status: action.status };
    case "dismissed":
      return { ...state, error: null };
    case "failed":
      return { ...state, status: "idle", error: action.message };
    case "reset":
      return { ...initialState, error: action.message ?? null };
  }
}
