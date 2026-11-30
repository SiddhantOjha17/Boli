"use client";

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { ArrowIcon } from "./Icons";

/**
 * Where the person's answer goes. It is built for dictation with the Wispr Flow app, which types
 * into whatever text box has focus: so this box is always on screen, takes focus again after
 * every reply, and only sends on Enter or the Send button (never on a pause), so a dictated
 * sentence can be read and fixed first. Shift+Enter starts a new line.
 */
export function AnswerBox({
  onSend,
  busy,
  focusKey,
  placeholder = "Your answer",
  autoFocus = true,
}: {
  onSend: (text: string) => void;
  /** True while Boli is working on the last answer: the box keeps focus but will not send. */
  busy: boolean;
  /** Changes whenever a new reply arrives; the box takes focus each time. */
  focusKey: unknown;
  placeholder?: string;
  autoFocus?: boolean;
}) {
  const [text, setText] = useState("");
  const [focused, setFocused] = useState(false);
  const field = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (autoFocus) field.current?.focus({ preventScroll: true });
  }, [focusKey, autoFocus]);

  const canSend = !busy && text.trim().length > 0;

  function send() {
    if (!canSend) return;
    onSend(text);
    setText("");
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    send();
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor="answer" className="eyebrow">
          Your answer
        </label>
        <span
          data-testid="dictation-state"
          className={`text-xs font-medium ${focused ? "text-vermilion" : "text-ink-3"}`}
        >
          {busy
            ? "One moment…"
            : focused
              ? "Ready for dictation"
              : "Tap the box to type or dictate"}
        </span>
      </div>
      <div
        className={`flex items-end gap-2 rounded-paper border bg-sheet p-2 transition-colors ${
          focused ? "border-vermilion" : "border-rule-strong"
        }`}
      >
        <textarea
          id="answer"
          ref={field}
          value={text}
          rows={2}
          readOnly={busy}
          aria-busy={busy}
          enterKeyHint="send"
          autoComplete="off"
          autoCorrect="off"
          spellCheck={false}
          placeholder={placeholder}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKeyDown}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          data-testid="answer"
          className="max-h-40 min-h-[3.25rem] flex-1 resize-none bg-transparent px-1 py-1 font-serif text-xl leading-snug text-stamp outline-none placeholder:text-ink-3/70"
        />
        <button
          type="button"
          onClick={send}
          disabled={!canSend}
          data-testid="send"
          className="flex h-11 items-center gap-1.5 rounded-paper bg-vermilion px-4 text-[0.95rem] font-semibold text-white transition-colors hover:bg-vermilion-deep disabled:bg-rule disabled:text-ink-3"
        >
          Send
          <ArrowIcon width={16} height={16} />
        </button>
      </div>
      <p className="hidden text-xs text-ink-3 lg:block">
        Dictate with Wispr Flow, then press <kbd className="font-sans font-semibold">Enter</kbd>.{" "}
        <kbd className="font-sans font-semibold">Shift + Enter</kbd> starts a new line.
      </p>
    </div>
  );
}
