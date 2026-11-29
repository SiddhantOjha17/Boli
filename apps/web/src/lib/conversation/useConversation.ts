"use client";

import { useEffect, useReducer, useState } from "react";
import { Api } from "../api/client";
import { ReplyPlayer } from "../audio/player";
import { ConversationController } from "./controller";
import { initialState, reducer, type State } from "./state";

/**
 * Features that default to on and can be switched off in the address: ?autolisten=0 (do not start
 * the microphone by itself) and ?sound=0 (do not play spoken replies). Useful for typing-only use,
 * quiet places, and automated tests.
 */
function queryFlag(name: "autolisten" | "sound"): boolean {
  if (typeof window === "undefined") return true;
  return new URLSearchParams(window.location.search).get(name) !== "0";
}

export interface Conversation {
  state: State;
  /** Microphone input level, 0..1, while listening. */
  level: number;
  controller: ConversationController;
}

export function useConversation(): Conversation {
  const [state, dispatch] = useReducer(reducer, initialState);
  const [level, setLevel] = useState(0);
  const [controller] = useState(
    () =>
      new ConversationController(
        new Api(),
        new ReplyPlayer({ sound: queryFlag("sound") }),
        dispatch,
        setLevel,
        {
          autoListen: queryFlag("autolisten"),
        },
      ),
  );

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

  return { state, level, controller };
}
