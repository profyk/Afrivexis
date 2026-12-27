"use client";
import { useId, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";
import { count, day, type Row } from "@afrivexis/shared";
import Link from "./link";

/** Charts for figures we counted ourselves. Colours come from the pair in globals.css that was tested for colour blindness, and every chart has its numbers as words too. */
export type Line = { key: string; label: string };
const INK = ["var(--color-keep)", "var(--color-leave)"];
/** A round number at or above the highest value. A quarter of it is a whole number too, so the side never says "2.5 people". */
const roof = (n: number) => { if (n <= 8) return n <= 4 ? 4 : 8; const p = 10 ** Math.max(0, Math.floor(Math.log10(n)) - 1); return [12, 16, 20, 40, 60, 80, 100].map((x) => x * p).find((x) => x >= n)!; };
const at = (rows: Row[], key: string, top: number) => rows.map((r, i) => [(i / Math.max(1, rows.length - 1)) * 100, 100 - ((r[key] ?? 0) / top) * 100]);
const line = (p: number[][]) => p.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(2)} ${y.toFixed(2)}`).join("");

/** One white panel with a heading. */
export const Panel = ({ title, intro, children, side, className = "" }: { title: string; intro?: ReactNode; children: ReactNode; side?: ReactNode; className?: string }) => <section className={`card min-w-0 !p-5 ${className}`}><div className="mb-4 flex flex-wrap items-start justify-between gap-x-4 gap-y-2"><div><h2 className="!text-[1.1rem]">{title}</h2>{intro && <p className="mt-0.5 text-[.925rem] text-soft">{intro}</p>}</div>{side}</div>{children}</section>;

/** A number that matters, how it moved, and its recent shape. */
export function Stat({ label, value, note, tone = "plain", rows, of, href }: { label: string; value: ReactNode; note?: ReactNode; tone?: "plain" | "good" | "bad"; rows?: Row[]; of?: string; href?: string }) {
  const p = rows && of && rows.some((r) => r[of]) ? at(rows, of, Math.max(1, ...rows.map((r) => r[of] ?? 0))) : null;
  return <div className={`card relative flex min-w-0 flex-col !p-5 ${href ? "card-link" : ""}`}><dt className="text-[.95rem] text-soft">{href ? <Link href={href} className="cover">{label}</Link> : label}</dt><dd className="mt-1"><span className="font-head block text-[1.9rem] font-semibold leading-tight">{value}</span>{note && <span className={`mt-0.5 block text-[.9rem] ${tone === "good" ? "font-semibold text-good" : tone === "bad" ? "font-semibold text-bad" : "text-soft"}`}>{note}</span>}</dd>
    {p && <dd aria-hidden="true" className="mt-auto pt-3"><svg viewBox="0 -4 100 108" preserveAspectRatio="none" className="h-9 w-full"><path d={`${line(p)}L100 104L0 104Z`} fill={INK[0]} opacity=".1" /><path d={line(p)} fill="none" stroke={INK[0]} strokeWidth="2" strokeLinejoin="round" vectorEffect="non-scaling-stroke" /></svg></dd>}</div>;
}

/** One or two figures over time. Point at it, or use the arrow keys, to read one moment. */
export function Lines({ rows, series, label, when = day, show = count }: { rows: Row[]; series: Line[]; label: string; when?: (d: string) => string; show?: (n: number) => string }) {
  const [i, pick] = useState<number | null>(null), id = useId(), top = roof(Math.max(0, ...rows.flatMap((r) => series.map((s) => r[s.key] ?? 0)))), r = i === null ? null : rows[i];
  if (!rows.length) return null;
  const move = (e: PointerEvent<HTMLDivElement>) => { const b = e.currentTarget.getBoundingClientRect(); pick(Math.min(rows.length - 1, Math.max(0, Math.round(((e.clientX - b.left) / b.width) * (rows.length - 1))))); };
  const key = (e: KeyboardEvent) => { const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (step) { e.preventDefault(); pick(Math.min(rows.length - 1, Math.max(0, (i ?? rows.length) + step))); } else if (e.key === "Escape") pick(null); };
  const left = i === null ? 0 : (i / Math.max(1, rows.length - 1)) * 100, none = rows.every((x) => series.every((s) => !x[s.key]));
  return <figure>
    {series.length > 1 && <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-[.925rem]">{series.map((s, n) => <li key={s.key} className="flex items-center gap-2"><span aria-hidden="true" className="h-0.5 w-5 rounded" style={{ background: INK[n] }} />{s.label}</li>)}</ul>}
    <div className="flex gap-2"><div aria-hidden="true" className="flex h-52 w-9 shrink-0 flex-col justify-between text-right text-[.8rem] leading-none tabular-nums text-soft">{[1, .75, .5, .25, 0].map((x) => <span key={x}>{show(top * x)}</span>)}</div>
      <div role="group" tabIndex={0} aria-label={`${label}. Use the left and right arrow keys to read each point.`} aria-describedby={id} className="relative mt-[.35rem] h-[calc(13rem-.7rem)] min-w-0 grow touch-pan-y" onPointerMove={move} onPointerDown={move} onPointerLeave={() => pick(null)} onBlur={() => pick(null)} onKeyDown={key}>
        {[0, 25, 50, 75, 100].map((y) => <span key={y} aria-hidden="true" className={`absolute inset-x-0 h-px ${y === 100 ? "bg-edge" : "bg-line"}`} style={{ top: `${y}%` }} />)}
        <svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full overflow-visible">{series.map((s, n) => { const p = at(rows, s.key, top); return <g key={s.key}>{series.length === 1 && <path d={`${line(p)}L100 100L0 100Z`} fill={INK[n]} opacity=".1" />}<path d={line(p)} fill="none" stroke={INK[n]} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" /></g>; })}</svg>
        {none && <p className="absolute inset-0 flex items-center justify-center text-soft"><span className="rounded bg-surface px-2">Nothing in this period yet</span></p>}
        {r && <><span aria-hidden="true" className="absolute inset-y-0 w-px bg-edge" style={{ left: `${left}%` }} />{series.map((s, n) => <span key={s.key} aria-hidden="true" className="absolute size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface" style={{ left: `${left}%`, top: `${100 - ((r[s.key] ?? 0) / top) * 100}%`, background: INK[n] }} />)}</>}
        <div id={id} aria-live="polite" className={r ? "pointer-events-none absolute top-1 z-10 w-max max-w-[14rem] rounded-[9px] border border-line bg-surface px-3 py-2 text-[.9rem] shadow-lg" : "sr-only"} style={r ? left > 50 ? { right: `calc(${100 - left}% + .75rem)` } : { left: `calc(${left}% + .75rem)` } : undefined}>{r && <><p className="text-soft">{when(r.day)}</p>{series.map((s, n) => <p key={s.key} className="flex items-center gap-2"><span aria-hidden="true" className="h-0.5 w-4 rounded" style={{ background: INK[n] }} /><strong className="tabular-nums">{show(r[s.key] ?? 0)}</strong> {s.label}</p>)}</>}</div>
      </div></div>
    <div aria-hidden="true" className="ml-11 mt-2 flex justify-between text-[.85rem] text-soft"><span>{when(rows[0].day)}</span><span>{when(rows.at(-1)!.day)}</span></div>
    <details className="mt-2"><summary className="link inline-block py-1 text-[.925rem]">See the numbers</summary><div className="relative max-h-80 overflow-auto" tabIndex={0} role="group" aria-label={`${label}, as a table`}><table className="table mt-1"><thead><tr><th scope="col">Date</th>{series.map((s) => <th key={s.key} scope="col">{s.label}</th>)}</tr></thead><tbody>{[...rows].reverse().map((x) => <tr key={x.day}><td>{when(x.day)}</td>{series.map((s) => <td key={s.key} className="tabular-nums">{show(x[s.key] ?? 0)}</td>)}</tr>)}</tbody></table></div></details></figure>;
}

/** Which is bigger: one bar for each name, with its number at the end. */
export function Bars({ rows, empty = "Nothing to show yet.", show = count }: { rows: { label: ReactNode; key: string; value: number; href?: string }[]; empty?: string; show?: (n: number) => string }) {
  const top = Math.max(1, ...rows.map((r) => r.value));
  if (!rows.some((r) => r.value)) return <p className="text-soft">{empty}</p>;
  return <ul className="space-y-3">{rows.map((r) => <li key={r.key}><div className="flex items-baseline justify-between gap-3 text-[.95rem]">{r.href ? <Link href={r.href} className="min-w-0 font-medium hover:underline">{r.label}</Link> : <span className="min-w-0">{r.label}</span>}<strong className="tabular-nums">{show(r.value)}</strong></div><div aria-hidden="true" className="mt-1 h-2.5 rounded-r-[4px] bg-sky"><div className="h-full rounded-r-[4px]" style={{ width: `${(r.value / top) * 100}%`, minWidth: r.value ? "4px" : 0, background: INK[0] }} /></div></li>)}</ul>;
}
