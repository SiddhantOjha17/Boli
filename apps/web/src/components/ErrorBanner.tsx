export function ErrorBanner({ message, onDismiss }: { message: string; onDismiss: () => void }) {
  return (
    <div
      role="alert"
      data-testid="error"
      className="mx-4 mb-3 flex items-start justify-between gap-3 rounded-2xl border border-rose-300 bg-rose-50 p-4 text-base text-rose-900"
    >
      <p>{message}</p>
      <button
        type="button"
        onClick={onDismiss}
        className="shrink-0 rounded-lg px-3 py-1 font-semibold text-rose-900 underline"
      >
        OK
      </button>
    </div>
  );
}
