"use client";
import { useId, useState, useSyncExternalStore } from "react";
import { plural } from "@afrivexis/shared";

type Kept = { brick: string; days: string[] };
const STORE = "wall", EMPTY: Kept = { brick: "", days: [] }, watchers = new Set<() => void>();
const watch = (f: () => void) => { watchers.add(f); addEventListener("storage", f); return () => { watchers.delete(f); removeEventListener("storage", f); }; };
let memory = ""; // used when the browser refuses to keep anything
const raw = () => { try { return localStorage.getItem(STORE) ?? memory; } catch { return memory; } };
function read(text: string): Kept { try { const x = JSON.parse(text); return typeof x.brick === "string" && Array.isArray(x.days) ? x : EMPTY; } catch { return EMPTY; } }
function save(x: Kept) { memory = JSON.stringify(x); try { localStorage.setItem(STORE, memory); } catch { /* private browsing */ } watchers.forEach((f) => f()); }
/** The day where the person is, not the day in London. */
const local = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const daysAgo = (n: number) => { const d = new Date(); d.setDate(d.getDate() - n); return local(d); };

/** The castle from the ground up. Each row lists its stretches of bricks as [first, last]. Together they are 365, one for each day of a year. */
const GATE = [[0, 11], [17, 28]], ARCH = [[0, 12], [16, 28]], FULL = [[0, 28]], TOWERS = [[0, 6], [10, 18], [22, 28]], KEEP = [[10, 18]], at = (...x: number[]) => x.map((n) => [n, n]);
const ROWS = [GATE, GATE, GATE, GATE, GATE, ARCH, FULL, FULL, FULL, [[0, 6], [8, 8], [10, 18], [20, 20], [22, 28]], TOWERS, TOWERS, TOWERS, [...at(0, 2, 4, 6), [10, 18], ...at(22, 24, 26, 28)], KEEP, at(10, 12, 14, 16, 18), at(14), at(14), [[14, 15]], [[14, 16]]];
const BRICKS = ROWS.flatMap((row, y) => row.flatMap(([a, b]) => Array.from({ length: b - a + 1 }, (_, i) => [a + i, y] as const)));
const YEAR = BRICKS.length, W = 20, H = 12, GOLD = ["#e0a11b", "#f0bf55", "#c98a12"];
const place = ([x, y]: readonly [number, number]) => `M${x * W + 1} ${(ROWS.length - 1 - y) * H + 1}h${W - 2}v${H - 2}h${2 - W}z`;
function Castle({ laid }: { laid: number }) {
  const n = Math.min(laid, YEAR);
  return <svg viewBox={`0 0 ${29 * W} ${ROWS.length * H}`} role="img" aria-label={`A castle of ${YEAR} bricks. ${n ? `${plural(n, "brick")} laid` : "None are laid yet"}.`} className="h-auto w-full">
    <path d={BRICKS.slice(n).map(place).join("")} fill="#fff" fillOpacity=".1" stroke="#fff" strokeOpacity=".28" />
    {GOLD.map((c, i) => <path key={c} fill={c} d={BRICKS.slice(0, n).filter((_, k) => (k * 7) % 3 === i || (i === 0 && k === n - 1)).map(place).join("")} />)}
  </svg>;
}

/** One small promise and a brick for each day it is kept. It stays in this browser and is never sent to us. */
export function Wall({ title, intro }: { title: string; intro?: string }) {
  const text = useSyncExternalStore(watch, raw, () => null), id = useId(), [change, setChange] = useState(false), [draft, setDraft] = useState("");
  const { brick, days } = read(text ?? ""), ready = text !== null, today = ready ? daysAgo(0) : "", done = days.includes(today), n = days.length, back = n > 0 && !done && !days.includes(daysAgo(1));
  const choose = (e: React.FormEvent) => { e.preventDefault(); const b = draft.trim(); if (!b) return; save({ brick: b, days }); setChange(false); };
  return <section id="wall" className="on-navy bg-navy text-white"><div className="wrap grid items-center gap-x-14 gap-y-8 py-10 lg:grid-cols-[1fr_1.15fr] lg:py-14">
    <div><h1 className="text-white">{title}</h1>{intro && <p className="mt-3 max-w-lg text-[1.15rem] text-[#dbe4f5]">{intro}</p>}
      <div className="mt-7 min-h-44 max-w-lg">{!brick || change
        ? <form onSubmit={choose}><label htmlFor={id} className="font-semibold">What is your brick? Choose something small enough for your worst day.</label><div className="mt-2 flex flex-wrap gap-2"><input id={id} className="field min-w-0 flex-1 basis-56 text-ink" required maxLength={80} placeholder="Read two pages" value={draft} onChange={(e) => setDraft(e.target.value)} /><button className="btn btn-gold" disabled={!ready}>{brick ? "Save" : "Start my wall"}</button></div></form>
        : <><p className="text-[#dbe4f5]">{back ? "Welcome back. A missed day doesn’t break a wall." : done ? "Today’s brick is down. See you tomorrow." : "Your brick for today:"}</p><p className="font-head mt-1 text-[1.35rem] font-semibold">{brick}</p>
          <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2">{done ? <button type="button" className="min-h-11 underline underline-offset-4" onClick={() => save({ brick, days: days.filter((d) => d !== today) })}>Take it back</button> : <button type="button" className="btn btn-gold" onClick={() => save({ brick, days: [...days, daysAgo(0)] })}>I did it. Lay today’s brick</button>}<button type="button" className="min-h-11 underline underline-offset-4" onClick={() => { setDraft(brick); setChange(true); }}>Change my brick</button></div></>}
        {brick && <p className="mt-3 font-semibold text-gold" role="status">{n >= YEAR ? `${plural(n, "brick")} laid. You built your castle.` : `${plural(n, "brick")} laid. ${YEAR - n} to go.`}</p>}</div>
      <p className="mt-3 max-w-lg text-[.925rem] text-[#d5def0]">Your wall stays in this browser. We never see it.</p></div>
    <Castle laid={n} />
  </div><div aria-hidden="true" className="weave" /></section>;
}
