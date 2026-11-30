import { CloseIcon } from "./Icons";

/** A plain notice at the top of the page; stays until dismissed or the next reply arrives. */
export function ErrorNote({ message, onDismiss }: { message: string; onDismiss: () => void }) {
  return (
    <div
      role="alert"
      data-testid="error"
      className="flex items-start gap-3 border-b border-alert/40 bg-[#f6e3de] px-4 py-3 text-alert"
    >
      <p className="flex-1 text-[0.95rem] font-medium">{message}</p>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss"
        className="-m-1 rounded-paper p-1 hover:bg-alert/10"
      >
        <CloseIcon />
      </button>
    </div>
  );
}
