import Link from "./link";
import type { ReactNode } from "react";
import { daysLeft, STATUS, type Tone , words } from "@afrivexis/shared";

const TONE: Record<Tone, string> = { good: "bg-goodbg text-good", warn: "bg-warnbg text-warn", bad: "bg-badbg text-bad", info: "bg-sky text-head", plain: "bg-mist text-soft ring-1 ring-line", gold: "bg-sun text-bronze" };
export const Badge = ({ tone = "plain", children, title, long }: { tone?: Tone; children: ReactNode; title?: string; long?: boolean }) => <span className={`badge ${TONE[tone]}${long ? " min-w-0 whitespace-normal wrap-anywhere" : ""}`} title={title}>{children}</span>;
export function Status({ value }: { value: string }) { const s = STATUS[value]; return <Badge tone={s?.tone ?? "plain"} title={s?.means}>{s?.label ?? words(value)}</Badge>; }
export function Closing({ at }: { at?: string | null }) { const d = daysLeft(at); return d ? <Badge tone={d.past ? "plain" : d.soon ? "warn" : "info"}>{d.text}</Badge> : <Badge>No closing date given</Badge>; }

export function PageHead({ title, intro, children, back }: { title: string; intro?: ReactNode; children?: ReactNode; back?: { href: string; label: string } }) {
  return <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
    <div className="max-w-3xl">{back && <Link href={back.href} className="link mb-2 inline-block text-[.95rem]">{back.label}</Link>}<h1>{title}</h1>{intro && <div className="mt-2 text-soft">{intro}</div>}</div>
    {children && <div className="flex flex-wrap gap-2">{children}</div>}
  </div>;
}
export const Empty = ({ title, children }: { title: string; children?: ReactNode }) => <div className="empty rounded-[10px] bg-mist px-5 py-8 text-center"><p className="font-head font-semibold">{title}</p>{children && <div className="mx-auto mt-2 max-w-prose text-soft">{children}</div>}</div>;
export const Note = ({ tone = "info", title, children }: { tone?: "info" | "warn" | "bad" | "good"; title?: string; children?: ReactNode }) => <div role={tone === "bad" ? "alert" : undefined} className={`rounded-[10px] px-4 py-3 ${TONE[tone]}`}>{title && <p className="font-semibold">{title}</p>}{children && <div className={title ? "mt-1" : ""}>{children}</div>}</div>;
export function Facts({ items }: { items: [string, ReactNode][] }) {
  return <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-[minmax(9rem,auto)_1fr]">{items.filter(([, v]) => v !== null && v !== undefined && v !== "" && v !== false).map(([k, v]) => <div key={k} className="contents"><dt className="text-soft max-sm:-mb-2">{k}</dt><dd className="font-medium">{v}</dd></div>)}</dl>;
}
export function Pager({ page, size, total, href }: { page: number; size: number; total: number; href: (p: number) => string }) {
  const last = Math.max(1, Math.ceil(total / (size || 1)));
  if (last < 2) return null;
  return <nav aria-label="Pages" className="mt-6 flex items-center justify-between gap-3">
    {page > 1 ? <Link className="btn btn-line" href={href(page - 1)} rel="prev">Previous</Link> : <span />}<span className="text-soft">Page {page} of {last}</span>{page < last ? <Link className="btn btn-line" href={href(page + 1)} rel="next">Next</Link> : <span />}
  </nav>;
}
/** An outside address. Only http and https links are ever drawn. */
export const Out = ({ href, children, className = "link" }: { href?: string | null; children: ReactNode; className?: string }) => href && /^https?:\/\//.test(href) ? <a href={href} target="_blank" rel="noopener noreferrer nofollow" className={className}>{children}<span className="sr-only"> (opens in a new tab)</span></a> : <>{children}</>;
