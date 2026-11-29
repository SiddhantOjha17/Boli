import type { Status } from "@/lib/conversation/state";
import { MicIcon, SpeakerIcon, StopIcon } from "./icons";

const LABELS: Record<Status, string> = {
  idle: "Tap to speak",
  speaking: "Assistant is speaking. Tap to answer now",
  listening: "Listening. Tap to stop",
  thinking: "Working on it",
};

/** The one big control. Its ring grows with the voice level while listening. */
export function MicButton({
  status,
  level,
  onClick,
  disabled,
}: {
  status: Status;
  level: number;
  onClick: () => void;
  disabled?: boolean;
}) {
  const listening = status === "listening";
  const ring = listening ? 1 + Math.min(level * 14, 0.5) : 1;
  const color =
    status === "listening"
      ? "bg-rose-600 text-white"
      : status === "speaking"
        ? "bg-amber-500 text-white"
        : status === "thinking"
          ? "bg-stone-400 text-white"
          : "bg-teal-700 text-white";

  return (
    <div className="relative flex h-40 w-40 items-center justify-center">
      <span
        aria-hidden
        className={`absolute inset-0 rounded-full ${listening ? "bg-rose-200" : "bg-transparent"} transition-transform duration-100`}
        style={{ transform: `scale(${ring})` }}
      />
      <button
        type="button"
        onClick={onClick}
        disabled={disabled || status === "thinking"}
        aria-label={LABELS[status]}
        data-status={status}
        data-testid="mic"
        className={`relative flex h-28 w-28 items-center justify-center rounded-full shadow-lg outline-offset-4 transition active:scale-95 disabled:opacity-70 ${color}`}
      >
        {listening ? (
          <StopIcon className="h-12 w-12" />
        ) : status === "speaking" ? (
          <SpeakerIcon className="h-12 w-12" />
        ) : status === "thinking" ? (
          <span className="h-10 w-10 animate-spin rounded-full border-4 border-white/40 border-t-white" />
        ) : (
          <MicIcon className="h-12 w-12" />
        )}
      </button>
    </div>
  );
}
