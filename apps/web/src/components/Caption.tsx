import { SpeakerIcon } from "./icons";

/**
 * What the assistant said. The last line is the question to answer, so it is the biggest;
 * everything before it (explanations, notices) is smaller and softer.
 */
export function Caption({ lines, onReplay }: { lines: string[]; onReplay: () => void }) {
  const lead = lines.slice(0, -1);
  const last = lines.at(-1);
  return (
    <section
      aria-live="polite"
      data-testid="caption"
      className="w-full rounded-3xl bg-white p-5 shadow-sm"
    >
      {lead.map((line, i) => (
        <p key={`${i}-${line}`} className="mb-2 text-lg leading-relaxed text-stone-500">
          {line}
        </p>
      ))}
      {last && <p className="text-2xl leading-relaxed font-medium text-stone-900">{last}</p>}
      <button
        type="button"
        onClick={onReplay}
        aria-label="Hear again"
        className="mt-3 inline-flex items-center gap-2 rounded-full bg-stone-100 px-4 py-2 text-stone-700"
      >
        <SpeakerIcon className="h-5 w-5" />
      </button>
    </section>
  );
}

/** Keeps the microphone reachable however long the text above it grows. */
export function StickyBottom({ children }: { children: React.ReactNode }) {
  return (
    <div className="sticky bottom-0 z-10 -mx-4 mt-auto flex w-[calc(100%+2rem)] flex-col items-center bg-gradient-to-t from-stone-100 via-stone-100 to-transparent px-4 pt-2 pb-3">
      {children}
    </div>
  );
}
