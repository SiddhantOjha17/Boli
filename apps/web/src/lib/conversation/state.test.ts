import { describe, expect, it } from "vitest";
import type { Layout, Reply } from "../api/client";
import { initialState, reducer, screenFor } from "./state";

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
    pdf_base64: null,
    result_pages_base64: [],
    attention: [],
    ...extra,
  };
}

const layout: Layout = { form_title: "t", pages: [], fields: [], current: null };

describe("screenFor", () => {
  it("maps conversation phases to screens", () => {
    expect(screenFor("choosing_form")).toBe("need");
    expect(screenFor("collecting")).toBe("workspace");
    expect(screenFor("confirming")).toBe("workspace");
    expect(screenFor("readback")).toBe("workspace");
    expect(screenFor("correcting")).toBe("workspace");
    expect(screenFor("done")).toBe("result");
  });
});

describe("reducer", () => {
  it("starts on the home screen with nothing in progress", () => {
    expect(initialState.screen).toBe("home");
    expect(initialState.sessionId).toBeNull();
    expect(initialState.layout).toBeNull();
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

  it("choosing a form moves to the workspace and keeps the session", () => {
    const started = reducer(initialState, {
      type: "started",
      languageId: "hi",
      sessionId: "s1",
      reply: reply("choosing_form"),
    });
    const next = reducer(started, { type: "replied", reply: reply("collecting") });
    expect(next.screen).toBe("workspace");
    expect(next.sessionId).toBe("s1");
  });

  it("finishing moves to the result screen", () => {
    const next = reducer(initialState, { type: "replied", reply: reply("done") });
    expect(next.screen).toBe("result");
  });

  it("a reply clears a previous error", () => {
    const failed = reducer(initialState, { type: "failed", message: "x" });
    expect(reducer(failed, { type: "replied", reply: reply("collecting") }).error).toBeNull();
  });

  it("the layout is stored and survives later replies", () => {
    const withLayout = reducer(initialState, { type: "layout", layout });
    const next = reducer(withLayout, { type: "replied", reply: reply("collecting") });
    expect(next.layout).toBe(layout);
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
      { ...initialState, sessionId: "s", screen: "workspace" },
      { type: "failed", message: "x" },
    );
    expect(reducer(failed, { type: "dismissed" })).toMatchObject({
      error: null,
      sessionId: "s",
      screen: "workspace",
    });
  });

  it("reset starts over, forgets the layout, and can carry a message", () => {
    const next = reducer(
      { ...initialState, sessionId: "s", screen: "workspace", layout },
      { type: "reset", message: "session expired" },
    );
    expect(next).toMatchObject({
      screen: "home",
      sessionId: null,
      layout: null,
      error: "session expired",
    });
  });
});
