"use client";

import { useEffect, useReducer, useState } from "react";
import { Api } from "../api/client";
import { ReplyPlayer } from "../audio/player";
import { ConversationController } from "./controller";
import { initialState, reducer, type State } from "./state";

/**
 * ?sound=0 turns spoken replies off (quiet places, typing-only use, tests). The server is told
 * too, so it does not generate speech nobody will hear.
 */
function soundEnabled(): boolean {
  if (typeof window === "undefined") return true;
  return new URLSearchParams(window.location.search).get("sound") !== "0";
}

export interface Conversation {
  state: State;
  controller: ConversationController;
}

export function useConversation(): Conversation {
  const [state, dispatch] = useReducer(reducer, initialState);
  const [controller] = useState(() => {
    const sound = soundEnabled();
    return new ConversationController(
      new Api(undefined, { speak: sound }),
      new ReplyPlayer({ sound }),
      dispatch,
    );
  });

  useEffect(() => {
    controller.sync(state);
  }, [controller, state]);

  useEffect(() => {
    const sessionId = state.sessionId;
    if (!sessionId) return;
    const leave = () =>
      void fetch(`/api/sessions/${sessionId}`, { method: "DELETE", keepalive: true });
    window.addEventListener("pagehide", leave);
    return () => window.removeEventListener("pagehide", leave);
  }, [state.sessionId]);

  useEffect(() => () => controller.dispose(), [controller]);

  return { state, controller };
}
