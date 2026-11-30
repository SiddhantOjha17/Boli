/** The name, in Latin and in Devanagari: "Boli" is बोली, which means speech or dialect. */
export function Wordmark({ size = "md" }: { size?: "md" | "lg" }) {
  const big = size === "lg";
  return (
    <span className="inline-flex items-baseline gap-2.5 text-ink">
      <span
        className={`font-serif font-semibold tracking-tight ${big ? "text-5xl sm:text-6xl" : "text-xl"}`}
      >
        Boli
      </span>
      <span
        lang="hi"
        className={`font-serif text-vermilion ${big ? "text-3xl sm:text-4xl" : "text-base"}`}
      >
        बोली
      </span>
    </span>
  );
}
