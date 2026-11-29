"use client";

import { useState } from "react";
import type { Reply } from "@/lib/api/client";
import type { Status } from "@/lib/conversation/state";
import { Caption, StickyBottom } from "./Caption";
import { FormPeek } from "./FormPeek";
import { MicButton } from "./MicButton";
import { TypeInstead } from "./NeedScreen";

export function ProgressBar({ done, total }: { done: number; total: number }) {
  const pct = total > 0 ? Math.round((done / total) * 100) : 0;
  return (
    <div
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={done}
      className="h-3 w-full overflow-hidden rounded-full bg-stone-200"
    >
      <div className="h-full bg-teal-600 transition-all" style={{ width: `${pct}%` }} />
    </div>
  );
}

export function TalkScreen({
  sessionId,
  reply,
  heard,
  status,
  level,
  onMic,
  onText,
  onReplay,
}: {
  sessionId: string;
  reply: Reply;
  heard: string | null;
  status: Status;
  level: number;
  onMic: () => void;
  onText: (text: string) => void;
  onReplay: () => void;
}) {
  const [typing, setTyping] = useState(false);
  const [text, setText] = useState("");
  const readingBack = reply.phase === "readback";

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col items-center gap-5 px-4 py-6">
      <header className="flex w-full flex-col gap-2">
        {reply.form_title && (
          <p className="truncate text-center text-sm font-medium text-stone-500">
            {reply.form_title}
          </p>
        )}
        <ProgressBar done={reply.progress.done} total={reply.progress.total} />
      </header>

      {reply.field_id && !readingBack && (
        <FormPeek sessionId={sessionId} fieldId={reply.field_id} />
      )}

      {reply.field_label && !readingBack && (
        <h1 data-testid="field-label" className="text-center text-4xl font-bold text-teal-900">
          {reply.field_label}
        </h1>
      )}

      <Caption lines={reply.lines} onReplay={onReplay} />

      {readingBack && <ReadbackList items={reply.items} />}

      {heard && (
        <p
          data-testid="heard"
          className="w-full rounded-2xl bg-teal-50 px-4 py-3 text-center text-xl text-teal-900"
        >
          “{heard}”
        </p>
      )}

      <StickyBottom>
        <MicButton status={status} level={level} onClick={onMic} />
        <TypeInstead
          open={typing}
          onToggle={() => setTyping((v) => !v)}
          text={text}
          onChange={setText}
          onSend={() => {
            onText(text);
            setText("");
          }}
        />
      </StickyBottom>
    </main>
  );
}

export function ReadbackList({ items }: { items: Reply["items"] }) {
  return (
    <ul
      data-testid="readback"
      className="w-full divide-y divide-stone-200 rounded-3xl bg-white shadow-sm"
    >
      {items.map((item) => (
        <li key={item.field_id} className="flex items-baseline justify-between gap-4 px-5 py-3">
          <span className="text-lg text-stone-500">{item.label}</span>
          <span
            className={`text-right text-xl font-semibold ${item.value ? "text-stone-900" : "text-stone-300"}`}
          >
            {item.value ?? "—"}
          </span>
        </li>
      ))}
    </ul>
  );
}
