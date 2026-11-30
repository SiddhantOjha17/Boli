"use client";

import { useEffect, useState } from "react";
import type { Reply } from "@/lib/api/client";
import { base64ToBlob } from "@/lib/audio/player";
import { DownloadIcon, PrintIcon, SpeakerIcon } from "./Icons";
import { Wordmark } from "./Wordmark";

/** The finished form, large, with a way to print or save it. */
export function Result({
  reply,
  languageId,
  onRestart,
  onReplay,
}: {
  reply: Reply;
  languageId: string;
  onRestart: () => void;
  onReplay: () => void;
}) {
  // Created and revoked in one effect so React's mount/unmount cycles cannot leave a dead URL.
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!reply.pdf_base64) return;
    const created = URL.createObjectURL(base64ToBlob(reply.pdf_base64, "application/pdf"));
    // syncing React state with an external resource (an object URL) is what effects are for
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setUrl(created);
    return () => URL.revokeObjectURL(created);
  }, [reply.pdf_base64]);

  return (
    <div
      lang={languageId}
      className="mx-auto grid min-h-dvh max-w-[1400px] lg:grid-cols-[minmax(0,62fr)_minmax(0,38fr)]"
    >
      <section
        aria-label="Your finished form"
        data-testid="result-pages"
        className="flex flex-col gap-5 bg-paper-deep px-4 py-6 sm:px-8 lg:min-h-dvh"
      >
        {reply.result_pages_base64.map((page, i) => (
          // eslint-disable-next-line @next/next/no-img-element -- the page was just made for this person
          <img
            key={i}
            src={`data:image/jpeg;base64,${page}`}
            alt={`Page ${i + 1} of your finished form`}
            className="w-full bg-white shadow-[0_1px_0_var(--color-rule-strong),0_8px_24px_-12px_rgb(27_26_23/0.35)]"
          />
        ))}
      </section>

      <aside className="flex flex-col gap-8 px-6 py-8 sm:px-10 lg:sticky lg:top-0 lg:h-dvh lg:overflow-y-auto">
        <Wordmark />

        <div data-testid="caption" className="settle space-y-3">
          <p className="eyebrow text-done">Your form is ready</p>
          {reply.lines.map((line, i) => (
            <p key={`${i}-${line}`} className="font-serif text-2xl leading-snug text-ink">
              {line}
            </p>
          ))}
          <button
            type="button"
            onClick={onReplay}
            className="inline-flex items-center gap-2 text-sm font-medium text-ink-2 hover:text-ink"
          >
            <SpeakerIcon /> Hear again
          </button>
        </div>

        {reply.attention.length > 0 && (
          <section
            data-testid="attention"
            className="border-l-[3px] border-vermilion bg-sheet px-4 py-3"
          >
            <p className="eyebrow mb-1 text-vermilion-deep">Please check</p>
            <ul className="list-disc pl-5 text-ink">
              {reply.attention.map((label) => (
                <li key={label}>{label}</li>
              ))}
            </ul>
          </section>
        )}

        {url && (
          <div className="flex flex-wrap gap-3">
            <a
              href={url}
              target="_blank"
              rel="noreferrer"
              data-testid="open-pdf"
              className="inline-flex h-12 items-center gap-2 rounded-paper bg-vermilion px-5 font-semibold text-white hover:bg-vermilion-deep"
            >
              <PrintIcon /> Open and print
            </a>
            <a
              href={url}
              download="form.pdf"
              data-testid="download-pdf"
              className="inline-flex h-12 items-center gap-2 rounded-paper border border-rule-strong bg-sheet px-5 font-semibold text-ink hover:border-ink"
            >
              <DownloadIcon /> Download
            </a>
          </div>
        )}

        <button
          type="button"
          onClick={onRestart}
          className="self-start text-sm font-medium text-ink-2 underline decoration-rule-strong underline-offset-4 hover:text-ink"
        >
          Fill another form
        </button>
      </aside>
    </div>
  );
}
