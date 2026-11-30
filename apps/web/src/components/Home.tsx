"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import type { Api, Language } from "@/lib/api/client";
import { Wordmark } from "./Wordmark";

/**
 * The first screen: what Boli does in one sentence, then the languages written in their own
 * scripts, so nobody has to read English to find theirs.
 */
export function Home({
  api,
  busy,
  onPick,
}: {
  api: Api;
  busy: boolean;
  onPick: (languageId: string) => void;
}) {
  const [languages, setLanguages] = useState<Language[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .languages()
      .then((list) => !cancelled && setLanguages(list))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [api]);

  return (
    <main className="mx-auto grid min-h-dvh w-full max-w-[1400px] gap-x-16 gap-y-12 px-6 py-8 sm:px-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:items-center lg:py-12">
      <section className="flex flex-col gap-8">
        <Wordmark size="lg" />
        <h1 className="max-w-[22ch] font-serif text-3xl leading-[1.15] text-ink sm:text-4xl">
          Answer a few questions in your own language. Boli writes the form.
        </h1>

        <div>
          <p className="eyebrow mb-3">Choose your language</p>
          {failed && (
            <p role="alert" data-testid="error" className="mb-3 text-alert">
              Cannot reach the server. Please check the internet and reload.
            </p>
          )}
          <ul
            data-testid="languages"
            className="grid grid-cols-2 border-l border-t border-rule-strong sm:grid-cols-3"
          >
            {(languages ?? []).map((language) => (
              <li key={language.id} className="border-b border-r border-rule-strong">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    setPicked(language.id);
                    onPick(language.id);
                  }}
                  data-language={language.id}
                  lang={language.id}
                  className="group flex h-full min-h-[5.25rem] w-full flex-col items-start justify-between gap-1 px-4 py-3 text-left transition-colors hover:bg-sheet focus-visible:bg-sheet disabled:cursor-wait disabled:opacity-50"
                >
                  <span className="font-serif text-2xl leading-tight text-ink decoration-vermilion decoration-2 underline-offset-[6px] group-hover:underline group-focus-visible:underline">
                    {language.name}
                  </span>
                  <span className="eyebrow !tracking-[0.08em]">
                    {picked === language.id && busy ? "Starting…" : language.english_name}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          {languages === null && !failed && (
            <p className="mt-3 text-sm text-ink-3" aria-live="polite">
              Loading languages…
            </p>
          )}
        </div>
      </section>

      <figure className="m-0 flex flex-col gap-3 lg:pl-4">
        <div className="relative overflow-hidden rounded-paper border border-rule-strong bg-white shadow-[0_10px_30px_-16px_rgb(27_26_23/0.45)]">
          <Image
            src="/specimen.png"
            width={1500}
            height={734}
            alt="Part of an insurance enrolment form, filled in by Boli in blue ink, with one box marked in yellow"
            sizes="(min-width: 1024px) 50vw, 100vw"
            priority
            className="h-auto w-full"
          />
        </div>
        <figcaption className="max-w-[60ch] text-sm text-ink-2">
          <span className="eyebrow mr-2">A form Boli filled</span>
          PM Suraksha Bima Yojana enrolment. The name, address and numbers are made up. Boli asks
          about the marked box next.
        </figcaption>
      </figure>
    </main>
  );
}
