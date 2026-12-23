/** Where someone is in a form of several pages. */
export function Steps({ names, at }: { names: readonly string[]; at: number }) {
  return <nav aria-label="Steps" className="mb-6"><p className="mb-2 text-[.95rem] text-soft">Step {at + 1} of {names.length}: <strong className="text-ink">{names[at]}</strong></p>
    <ol className="flex gap-1.5">{names.map((n, i) => <li key={n} aria-current={i === at ? "step" : undefined} className={`h-2 grow rounded-full ${i < at ? "bg-tick" : i === at ? "bg-gold" : "bg-line"}`}><span className="sr-only">{n}{i < at ? ", done" : ""}</span></li>)}</ol></nav>;
}
export const MERCHANT_STEPS = ["About you", "Your email", "Your business", "What you do", "Check and open"] as const;
