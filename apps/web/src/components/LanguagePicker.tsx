"use client";

import { useEffect, useState } from "react";
import { Api, type Language } from "@/lib/api/client";
import { MicIcon } from "./icons";

/** Every language in its own script, as big tap targets: no reading in any other language needed. */
export function LanguagePicker({
  onPick,
  busy,
}: {
  onPick: (languageId: string) => void;
  busy: boolean;
}) {
  const [languages, setLanguages] = useState<Language[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    new Api()
      .languages()
      .then((list) => !cancelled && setLanguages(list))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col gap-6 px-4 py-8">
      <header className="flex flex-col items-center gap-3 text-teal-800">
        <span className="flex h-16 w-16 items-center justify-center rounded-full bg-teal-700 text-white">
          <MicIcon className="h-8 w-8" />
        </span>
        <h1 className="text-3xl font-bold tracking-tight">सुन के · SunKe</h1>
      </header>

      {failed && (
        <p role="alert" data-testid="error" className="rounded-2xl bg-rose-50 p-4 text-rose-900">
          Cannot reach the server. Please check the internet and reload.
        </p>
      )}

      <ul className="grid grid-cols-2 gap-3" data-testid="languages">
        {(languages ?? []).map((language) => (
          <li key={language.id}>
            <button
              type="button"
              disabled={busy}
              onClick={() => onPick(language.id)}
              data-language={language.id}
              className="flex h-28 w-full flex-col items-center justify-center gap-1 rounded-3xl border-2 border-teal-700/20 bg-white p-2 text-stone-900 shadow-sm transition active:scale-95 active:bg-teal-50 disabled:opacity-60"
            >
              <span className="text-3xl font-semibold leading-tight">{language.name}</span>
              <span className="text-sm text-stone-500">{language.english_name}</span>
            </button>
          </li>
        ))}
      </ul>
      {languages === null && !failed && (
        <p className="text-center text-stone-500" aria-live="polite">
          …
        </p>
      )}
    </main>
  );
}
