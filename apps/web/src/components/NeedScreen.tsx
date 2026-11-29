"use client";

import { useEffect, useRef, useState } from "react";
import { Api, type FormSummary, type Reply } from "@/lib/api/client";
import type { Status } from "@/lib/conversation/state";
import { CameraIcon, FileIcon, KeyboardIcon, SpeakerIcon } from "./icons";
import { MicButton } from "./MicButton";

export function NeedScreen({
  reply,
  status,
  level,
  onMic,
  onUpload,
  onChooseForm,
  onText,
  onReplay,
}: {
  reply: Reply;
  status: Status;
  level: number;
  onMic: () => void;
  onUpload: (file: File) => void;
  onChooseForm: (formId: string) => void;
  onText: (text: string) => void;
  onReplay: () => void;
}) {
  const [forms, setForms] = useState<FormSummary[]>([]);
  const [typing, setTyping] = useState(false);
  const [text, setText] = useState("");
  const camera = useRef<HTMLInputElement>(null);
  const picker = useRef<HTMLInputElement>(null);

  useEffect(() => {
    new Api()
      .library()
      .then(setForms)
      .catch(() => undefined);
  }, []);

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col items-center gap-6 px-4 py-8">
      <section
        aria-live="polite"
        data-testid="caption"
        className="w-full rounded-3xl bg-white p-5 text-2xl leading-relaxed text-stone-900 shadow-sm"
      >
        {reply.lines.map((line) => (
          <p key={line}>{line}</p>
        ))}
        <button
          type="button"
          onClick={onReplay}
          aria-label="Hear again"
          className="mt-3 inline-flex items-center gap-2 rounded-full bg-stone-100 px-4 py-2 text-base text-stone-700"
        >
          <SpeakerIcon className="h-5 w-5" />
        </button>
      </section>

      <MicButton status={status} level={level} onClick={onMic} />

      <div className="grid w-full grid-cols-2 gap-3">
        <button
          type="button"
          onClick={() => camera.current?.click()}
          aria-label="Photograph the form"
          data-testid="photo"
          className="flex h-20 items-center justify-center gap-3 rounded-2xl bg-white text-teal-800 shadow-sm active:bg-teal-50"
        >
          <CameraIcon className="h-9 w-9" />
        </button>
        <button
          type="button"
          onClick={() => picker.current?.click()}
          aria-label="Choose a form file"
          className="flex h-20 items-center justify-center gap-3 rounded-2xl bg-white text-teal-800 shadow-sm active:bg-teal-50"
        >
          <FileIcon className="h-9 w-9" />
        </button>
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
        <details className="w-full rounded-2xl bg-white p-3 shadow-sm">
          <summary className="cursor-pointer list-none text-center text-stone-600">
            <span aria-label="Forms we know" className="text-2xl">
              ☰
            </span>
          </summary>
          <ul className="mt-3 flex flex-col gap-2">
            {forms.map((form) => (
              <li key={form.id}>
                <button
                  type="button"
                  onClick={() => onChooseForm(form.id)}
                  className="w-full rounded-xl bg-stone-50 p-3 text-left text-lg text-stone-900 active:bg-teal-50"
                >
                  {form.title}
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}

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
    </main>
  );
}

export function TypeInstead({
  open,
  onToggle,
  text,
  onChange,
  onSend,
}: {
  open: boolean;
  onToggle: () => void;
  text: string;
  onChange: (value: string) => void;
  onSend: () => void;
}) {
  return (
    <div className="w-full">
      <button
        type="button"
        onClick={onToggle}
        aria-label="Type instead"
        aria-expanded={open}
        className="mx-auto flex h-12 w-12 items-center justify-center rounded-full text-stone-500 active:bg-stone-200"
      >
        <KeyboardIcon className="h-6 w-6" />
      </button>
      {open && (
        <form
          className="mt-2 flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            onSend();
          }}
        >
          <input
            value={text}
            onChange={(e) => onChange(e.target.value)}
            data-testid="typed"
            autoFocus
            className="min-w-0 flex-1 rounded-xl border-2 border-stone-300 bg-white px-4 py-3 text-xl"
          />
          <button
            type="submit"
            data-testid="send"
            className="rounded-xl bg-teal-700 px-5 text-lg font-semibold text-white"
          >
            ➤
          </button>
        </form>
      )}
    </div>
  );
}
