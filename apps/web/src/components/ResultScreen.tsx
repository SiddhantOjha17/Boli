"use client";

import { useEffect, useState } from "react";
import type { Reply } from "@/lib/api/client";
import { base64ToBlob } from "@/lib/audio/player";
import { CheckIcon, DownloadIcon, PrintIcon, RestartIcon } from "./icons";

export function ResultScreen({
  reply,
  onRestart,
  onReplay,
}: {
  reply: Reply;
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
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col items-center gap-5 px-4 py-8">
      <span className="flex h-20 w-20 items-center justify-center rounded-full bg-teal-700 text-white">
        <CheckIcon className="h-12 w-12" />
      </span>

      <section
        data-testid="caption"
        className="w-full rounded-3xl bg-white p-5 text-2xl leading-relaxed text-stone-900 shadow-sm"
      >
        {reply.lines.map((line, i) => (
          <p key={`${i}-${line}`} className={i > 0 ? "mt-2" : undefined}>
            {line}
          </p>
        ))}
        <button
          type="button"
          onClick={onReplay}
          aria-label="Hear again"
          className="mt-3 rounded-full bg-stone-100 px-4 py-2 text-stone-700"
        >
          🔊
        </button>
      </section>

      {reply.attention.length > 0 && (
        <section
          data-testid="attention"
          className="w-full rounded-2xl border border-amber-300 bg-amber-50 p-4 text-lg text-amber-900"
        >
          <p className="font-semibold">⚠</p>
          <ul className="mt-1 list-disc pl-6">
            {reply.attention.map((label) => (
              <li key={label}>{label}</li>
            ))}
          </ul>
        </section>
      )}

      {url && (
        <div className="grid w-full grid-cols-2 gap-3">
          <a
            href={url}
            target="_blank"
            rel="noreferrer"
            aria-label="Open and print the form"
            data-testid="open-pdf"
            className="flex h-20 items-center justify-center rounded-2xl bg-teal-700 text-white shadow"
          >
            <PrintIcon className="h-9 w-9" />
          </a>
          <a
            href={url}
            download="form.pdf"
            aria-label="Download the form"
            data-testid="download-pdf"
            className="flex h-20 items-center justify-center rounded-2xl bg-white text-teal-800 shadow"
          >
            <DownloadIcon className="h-9 w-9" />
          </a>
        </div>
      )}

      <button
        type="button"
        onClick={onRestart}
        aria-label="Fill another form"
        className="flex h-16 w-16 items-center justify-center rounded-full bg-stone-200 text-stone-700"
      >
        <RestartIcon className="h-7 w-7" />
      </button>
    </main>
  );
}
