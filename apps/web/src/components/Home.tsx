"use client";

import { useEffect, useState } from "react";
import type { Api, Health, Language } from "@/lib/api/client";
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
  const [health, setHealth] = useState<Health | null>(null);
  const [picked, setPicked] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .languages()
      .then((list) => !cancelled && setLanguages(list))
      .catch(() => !cancelled && setFailed(true));
    api
      .health()
      .then((h) => !cancelled && setHealth(h))
      .catch(() => undefined); // the language list reports an unreachable server
    return () => {
      cancelled = true;
    };
  }, [api]);

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-[1100px] flex-col justify-center gap-12 px-6 py-10 sm:px-10">
      <header className="flex flex-col gap-6">
        <Wordmark size="lg" />
        <h1 className="max-w-[26ch] font-serif text-3xl leading-[1.15] text-ink sm:text-5xl">
          Answer a few questions in your own language. Boli writes the form.
        </h1>
      </header>

      <section>
        {health && !health.keys_set && (
          <p
            role="status"
            data-testid="keys-missing"
            className="mb-6 border-l-[3px] border-vermilion bg-sheet px-4 py-3 text-ink"
          >
            <strong className="font-semibold">Key not set.</strong> Boli is running, but{" "}
            {health.missing_keys.join(" and ")} {health.missing_keys.length === 1 ? "is" : "are"}{" "}
            not set, so it cannot talk to its language and form services yet. Copy{" "}
            <code>.env.example</code> to <code>.env</code>, add the key and restart.
          </p>
        )}
        <p className="eyebrow mb-3">Choose your language</p>
        {failed && (
          <p role="alert" data-testid="error" className="mb-3 text-alert">
            Cannot reach the server. Please check the internet and reload.
          </p>
        )}
        <ul
          data-testid="languages"
          className="grid grid-cols-2 border-l border-t border-rule-strong sm:grid-cols-3 lg:grid-cols-4"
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
                className="group flex h-full min-h-[5.5rem] w-full flex-col items-start justify-between gap-1 px-4 py-3 text-left transition-colors hover:bg-sheet focus-visible:bg-sheet disabled:cursor-wait disabled:opacity-50"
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
      </section>
    </main>
  );
}
