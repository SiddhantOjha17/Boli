"use client";

import { useRef } from "react";
import type { Reply } from "@/lib/api/client";
import { AnswerBox } from "./AnswerBox";
import { CameraIcon, SpeakerIcon, UploadIcon } from "./Icons";
import { Wordmark } from "./Wordmark";

/**
 * Second screen: which form do you need? Name it and Boli finds it (in its own list, or on the
 * internet), or bring the form you were given.
 */
export function Need({
  reply,
  busy,
  languageId,
  onText,
  onUpload,
  onReplay,
}: {
  reply: Reply;
  busy: boolean;
  languageId: string;
  onText: (text: string) => void;
  onUpload: (file: File) => void;
  onReplay: () => void;
}) {
  const camera = useRef<HTMLInputElement>(null);
  const picker = useRef<HTMLInputElement>(null);

  return (
    <main
      lang={languageId}
      className="mx-auto flex min-h-dvh w-full max-w-[820px] flex-col gap-10 px-6 py-8 sm:px-10 lg:py-14"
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
          placeholder="For example: the form to join Atal Pension Yojana"
        />
        {busy ? (
          <p
            role="status"
            data-testid="looking"
            className="border-l-[3px] border-vermilion bg-sheet px-4 py-3 text-ink"
          >
            Looking for your form and reading it. If it is not in Boli&apos;s list, Boli searches
            for the official copy online. This can take up to a minute.
          </p>
        ) : (
          <p className="text-sm text-ink-2">
            Name the form or the scheme. Boli finds the official form, even if it has not seen it
            before, and then asks you its questions one by one.
          </p>
        )}
      </section>

      <aside className="flex flex-col gap-8 border-t border-rule pt-8">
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
      </aside>
    </main>
  );
}
