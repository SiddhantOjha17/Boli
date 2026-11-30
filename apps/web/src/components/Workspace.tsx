"use client";

import type { Api, Layout, Reply } from "@/lib/api/client";
import { AnswerBox } from "./AnswerBox";
import { FormViewer } from "./FormViewer";
import { SpeakerIcon } from "./Icons";
import { Wordmark } from "./Wordmark";

/**
 * The form-filling page. On a laptop the form takes the left ~60% and the conversation the
 * right; on a phone the form sits on top and the answer box is pinned to the bottom.
 */
export function Workspace({
  api,
  sessionId,
  languageId,
  reply,
  layout,
  busy,
  onText,
  onChange,
  onReplay,
  onRestart,
}: {
  api: Api;
  sessionId: string;
  languageId: string;
  reply: Reply;
  layout: Layout | null;
  busy: boolean;
  onText: (text: string) => void;
  onChange: (fieldId: string) => void;
  onReplay: () => void;
  onRestart: () => void;
}) {
  const reviewing = reply.phase === "readback";
  const lastLine = reply.lines.length - 1;

  return (
    <div lang={languageId} className="flex h-dvh flex-col">
      <header className="border-b border-rule bg-paper">
        <div className="flex items-center gap-4 px-4 py-2.5 sm:px-6">
          <Wordmark />
          <p
            className="min-w-0 flex-1 truncate text-sm text-ink-2"
            data-testid="form-title"
            title={reply.form_title ?? undefined}
          >
            {reply.form_title}
          </p>
          <button
            type="button"
            onClick={onRestart}
            className="text-sm font-medium text-ink-2 underline decoration-rule-strong underline-offset-4 hover:text-ink"
          >
            Start over
          </button>
        </div>
        <Progress done={reply.progress.done} total={reply.progress.total} />
      </header>

      <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] grid-rows-[minmax(11rem,36dvh)_minmax(0,1fr)] lg:grid-cols-[62fr_38fr] lg:grid-rows-1">
        <div className="min-h-0 border-b border-rule lg:border-b-0 lg:border-r">
          <FormViewer api={api} sessionId={sessionId} layout={layout} />
        </div>

        <aside className="flex min-h-0 flex-col">
          <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5 lg:px-8 lg:py-7">
            <p className="eyebrow mb-3" data-testid="step-label">
              {reviewing
                ? "Check your answers"
                : `Question ${Math.min(reply.progress.done + 1, reply.progress.total)} of ${reply.progress.total}`}
            </p>
            {reply.field_label && !reviewing && (
              <h1 data-testid="field-label" className="mb-3 text-sm font-semibold text-ink-2">
                {reply.field_label}
              </h1>
            )}

            <div data-testid="caption" key={reply.lines.join("|")} className="settle space-y-2.5">
              {reply.lines.map((line, i) => (
                <p
                  key={`${i}-${line}`}
                  className={`font-serif ${
                    i === lastLine
                      ? "text-[1.7rem] leading-snug text-ink lg:text-[2rem]"
                      : "text-lg text-ink-2"
                  }`}
                >
                  {line}
                </p>
              ))}
              <button
                type="button"
                onClick={onReplay}
                className="inline-flex items-center gap-2 pt-1 text-sm font-medium text-ink-2 hover:text-ink"
              >
                <SpeakerIcon /> Hear again
              </button>
            </div>

            {reviewing ? (
              <Review items={reply.items} busy={busy} onChange={onChange} />
            ) : (
              <SoFar layout={layout} />
            )}
          </div>

          <div className="border-t border-rule bg-paper px-5 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-3 lg:px-8 lg:pb-6 lg:pt-4">
            <AnswerBox
              onSend={onText}
              busy={busy}
              focusKey={reply}
              placeholder={reviewing ? "Say yes, or what to change" : "Your answer"}
            />
          </div>
        </aside>
      </div>
    </div>
  );
}

/** One tick per question: filled when answered, vermilion for the one being asked. */
function Progress({ done, total }: { done: number; total: number }) {
  return (
    <div
      role="progressbar"
      aria-label="Progress"
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={done}
      className="flex h-1.5 gap-[3px] px-4 pb-0 sm:px-6"
    >
      {Array.from({ length: total }, (_, i) => (
        <span
          key={i}
          className={`h-full flex-1 ${
            i < done ? "bg-ink" : i === done ? "bg-vermilion" : "bg-rule"
          }`}
        />
      ))}
    </div>
  );
}

function SoFar({ layout }: { layout: Layout | null }) {
  const answered = (layout?.fields ?? []).filter((f) => f.status === "answered" && f.answer);
  if (answered.length === 0) return null;
  return (
    <section className="mt-8" aria-label="Answers so far">
      <p className="eyebrow mb-2">So far</p>
      <ul data-testid="so-far" className="border-t border-rule-strong">
        {answered.map((field) => (
          <li
            key={field.id}
            className="flex items-baseline justify-between gap-4 border-b border-rule py-2"
          >
            <span className="text-sm text-ink-3">{field.title}</span>
            <span className="text-right font-serif text-lg text-stamp">{field.answer}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Review({
  items,
  busy,
  onChange,
}: {
  items: Reply["items"];
  busy: boolean;
  onChange: (fieldId: string) => void;
}) {
  return (
    <ul data-testid="readback" className="mt-6 border-t border-rule-strong">
      {items.map((item) => (
        <li key={item.field_id} className="flex items-baseline gap-3 border-b border-rule py-2.5">
          <div className="flex min-w-0 flex-1 flex-col">
            <span className="text-sm text-ink-3">{item.label}</span>
            <span className={`font-serif text-xl ${item.value ? "text-stamp" : "text-ink-3"}`}>
              {item.value ?? "—"}
            </span>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={() => onChange(item.field_id)}
            data-testid={`change-${item.field_id}`}
            className="text-sm font-medium text-vermilion underline underline-offset-4 hover:text-vermilion-deep disabled:opacity-50"
          >
            Change
          </button>
        </li>
      ))}
    </ul>
  );
}
