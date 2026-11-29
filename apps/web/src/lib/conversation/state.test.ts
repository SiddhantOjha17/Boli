import { describe, expect, it } from "vitest";
import type { Reply } from "../api/client";
import { initialState, reducer, screenFor, shouldAutoListen } from "./state";

function reply(phase: Reply["phase"], extra: Partial<Reply> = {}): Reply {
  return {
    lines: ["नमस्ते"],
    audio_base64: [],
    phase,
    field_id: null,
    field_label: null,
    form_title: null,
    items: [],
    progress: { done: 0, total: 0 },
    heard: null,
    pdf_base64: null,
    attention: [],
    ...extra,
  };
}

describe("screenFor", () => {
  it("maps conversation phases to screens", () => {
    expect(screenFor("choosing_form")).toBe("need");
    expect(screenFor("collecting")).toBe("talk");
    expect(screenFor("confirming")).toBe("talk");
    expect(screenFor("readback")).toBe("talk");
    expect(screenFor("correcting")).toBe("talk");
    expect(screenFor("done")).toBe("result");
  });
});

describe("reducer", () => {
  it("starts on the language screen with nothing in progress", () => {
    expect(initialState.screen).toBe("language");
    expect(initialState.sessionId).toBeNull();
  });

  it("a started session moves to the need screen and starts speaking", () => {
    const next = reducer(initialState, {
      type: "started",
      languageId: "hi",
      sessionId: "s1",
      reply: reply("choosing_form"),
    });
    expect(next).toMatchObject({ screen: "need", status: "speaking", sessionId: "s1" });
  });

  it("a reply moves to the talk screen once a form is chosen", () => {
    const started = reducer(initialState, {
      type: "started",
      languageId: "hi",
      sessionId: "s1",
      reply: reply("choosing_form"),
    });
    const next = reducer(started, { type: "replied", reply: reply("collecting") });
    expect(next.screen).toBe("talk");
    expect(next.sessionId).toBe("s1");
  });

  it("remembers what was heard until something new is heard", () => {
    const base = reducer(initialState, {
      type: "started",
      languageId: "hi",
      sessionId: "s",
      reply: reply("collecting"),
    });
    const heard = reducer(base, { type: "replied", reply: reply("collecting", { heard: "राम" }) });
    expect(heard.heard).toBe("राम");
    const typed = reducer(heard, { type: "replied", reply: reply("collecting", { heard: null }) });
    expect(typed.heard).toBe("राम");
  });

  it("a reply clears a previous error and the silence streak", () => {
    const failed = reducer({ ...initialState, silentStreak: 2 }, { type: "failed", message: "x" });
    const next = reducer(failed, { type: "replied", reply: reply("collecting") });
    expect(next.error).toBeNull();
    expect(next.silentStreak).toBe(0);
  });

  it("silence counts up and returns to idle", () => {
    const once = reducer({ ...initialState, status: "listening" }, { type: "silence" });
    expect(once).toMatchObject({ status: "idle", silentStreak: 1 });
    expect(reducer(once, { type: "silence" }).silentStreak).toBe(2);
  });

  it("a failure keeps the session so the person can retry", () => {
    const base = reducer(initialState, {
      type: "started",
      languageId: "ta",
      sessionId: "s9",
      reply: reply("collecting"),
    });
    const next = reducer(base, { type: "failed", message: "cannot reach the server" });
    expect(next).toMatchObject({
      sessionId: "s9",
      status: "idle",
      error: "cannot reach the server",
    });
  });

  it("dismissing an error clears it and keeps everything else", () => {
    const failed = reducer(
      { ...initialState, sessionId: "s", screen: "talk" },
      { type: "failed", message: "x" },
    );
    expect(reducer(failed, { type: "dismissed" })).toMatchObject({
      error: null,
      sessionId: "s",
      screen: "talk",
    });
  });

  it("reset starts over and can carry a message", () => {
    const next = reducer(
      { ...initialState, sessionId: "s", screen: "talk" },
      { type: "reset", message: "session expired" },
    );
    expect(next).toMatchObject({ screen: "language", sessionId: null, error: "session expired" });
  });
});

describe("shouldAutoListen", () => {
  it("listens on the need and talk screens", () => {
    expect(shouldAutoListen({ ...initialState, screen: "need" })).toBe(true);
    expect(shouldAutoListen({ ...initialState, screen: "talk" })).toBe(true);
  });

  it("never listens on the language or result screens", () => {
    expect(shouldAutoListen({ ...initialState, screen: "language" })).toBe(false);
    expect(shouldAutoListen({ ...initialState, screen: "result" })).toBe(false);
  });

  it("gives up after two silent recordings in a row", () => {
    expect(shouldAutoListen({ ...initialState, screen: "talk", silentStreak: 1 })).toBe(true);
    expect(shouldAutoListen({ ...initialState, screen: "talk", silentStreak: 2 })).toBe(false);
  });
});
