"use client";

import { useEffect, useRef, useState } from "react";
import type { Api, FormSummary, Reply } from "@/lib/api/client";
import { AnswerBox } from "./AnswerBox";
import { CameraIcon, SpeakerIcon, UploadIcon } from "./Icons";
import { Wordmark } from "./Wordmark";

/** Second screen: which form do you need? Say it, pick one we know, or bring your own. */
export function Need({
  api,
  reply,
  busy,
  languageId,
  onText,
  onUpload,
  onChooseForm,
  onReplay,
}: {
  api: Api;
  reply: Reply;
  busy: boolean;
  languageId: string;
  onText: (text: string) => void;
  onUpload: (file: File) => void;
  onChooseForm: (formId: string) => void;
  onReplay: () => void;
}) {
  const [forms, setForms] = useState<FormSummary[]>([]);
  const camera = useRef<HTMLInputElement>(null);
  const picker = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .library()
      .then((list) => !cancelled && setForms(list))
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [api]);

  return (
    <main
      lang={languageId}
      className="mx-auto grid min-h-dvh w-full max-w-[1200px] gap-x-16 gap-y-10 px-6 py-8 sm:px-10 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)] lg:py-12"
    >
      <section className="flex flex-col gap-8">
        <Wordmark />
        <div data-testid="caption" className="settle flex flex-col gap-3">
          {reply.lines.map((line, i) => (
            <p
              key={`${i}-${line}`}
              className={`font-serif ${
                i === reply.lines.length - 1
                  ? "text-3xl leading-snug text-ink sm:text-4xl"
                  : "text-xl text-ink-2"
              }`}
            >
              {line}
            </p>
          ))}
          <button
            type="button"
            onClick={onReplay}
            className="mt-1 inline-flex items-center gap-2 self-start text-sm font-medium text-ink-2 hover:text-ink"
          >
            <SpeakerIcon /> Hear again
          </button>
        </div>
        <AnswerBox
          onSend={onText}
          busy={busy}
          focusKey={reply}
          placeholder="For example: a form for crop insurance"
        />
      </section>

      <aside className="flex flex-col gap-8 lg:border-l lg:border-rule lg:pl-12">
        <div>
          <p className="eyebrow mb-3">Have the form with you?</p>
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => camera.current?.click()}
              data-testid="photo"
              className="inline-flex h-11 items-center gap-2 rounded-paper border border-rule-strong bg-sheet px-4 font-medium text-ink hover:border-ink"
            >
              <CameraIcon /> Photograph it
            </button>
            <button
              type="button"
              onClick={() => picker.current?.click()}
              className="inline-flex h-11 items-center gap-2 rounded-paper border border-rule-strong bg-sheet px-4 font-medium text-ink hover:border-ink"
            >
              <UploadIcon /> Choose a file
            </button>
          </div>
          <input
            ref={camera}
            type="file"
            accept="image/*"
            capture="environment"
            hidden
            onChange={(e) => e.target.files?.[0] && onUpload(e.target.files[0])}
          />
          <input
            ref={picker}
            type="file"
            accept="application/pdf,image/*"
            hidden
            data-testid="file"
            onChange={(e) => e.target.files?.[0] && onUpload(e.target.files[0])}
          />
        </div>

        {forms.length > 0 && (
          <div>
            <p className="eyebrow mb-3">Forms Boli already knows</p>
            <ul data-testid="library" className="border-t border-rule-strong">
              {forms.map((form) => (
                <li key={form.id} className="border-b border-rule">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onChooseForm(form.id)}
                    className="group flex w-full flex-col items-start gap-0.5 py-3 text-left disabled:opacity-50"
                  >
                    <span className="font-serif text-xl text-ink decoration-vermilion decoration-2 underline-offset-[5px] group-hover:underline">
                      {form.title}
                    </span>
                    <span className="text-sm text-ink-3">{form.purpose}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </aside>
    </main>
  );
}
