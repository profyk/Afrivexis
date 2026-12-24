import type { Row } from "./api";
import { count } from "./format";

/** Why something is a gap. */
export const GAP_KIND: Record<string, string> = { import: "We buy it from abroad", raw: "We sell it raw", need: "People still need it" };
export const GAP_SIDE: Record<string, string> = { buys: "Bought from other countries", sells: "Sold to other countries", raw: "Sold raw", made: "Sold after being made into something" };
export const GAP_UNIT: Record<string, string> = { usd: "US dollars", zar: "Rand", tonnes: "Tonnes", people: "People", homes: "Homes", percent: "Per cent" };
/** A large number the way people say it: 2.1 billion, 985 million. */
export function big(n: number) {
  for (const [size, word] of [[1e9, "billion"], [1e6, "million"]] as const) if (n >= size * 0.9995) { const x = n / size; return `${x < 10 || size === 1e9 ? Number(x.toFixed(1)) : Math.round(x)} ${word}`; }
  return count(n >= 1e5 ? Math.round(n / 1e3) * 1e3 : n);
}
export const figure = (f: Row) => { const n = big(f.amount); return f.unit === "usd" ? `US$${n}` : f.unit === "zar" ? `R${n}` : f.unit === "percent" ? `${n}%` : `${n} ${f.unit}`; };
/** Puts the two sides of a comparison together. A figure without another side stands alone. Only figures in the same unit and from the same year are compared. */
export function sides(figures: Row[]): { pairs: [Row, Row][]; single: Row[] } {
  const pairs: [Row, Row][] = [], single: Row[] = [];
  for (let i = 0; i < figures.length; i++) {
    const a = figures[i], b = figures[i + 1];
    if (b && ((a.side === "buys" && b.side === "sells") || (a.side === "raw" && b.side === "made")) && a.unit === b.unit && a.year === b.year) { pairs.push([a, b]); i++; } else single.push(a);
  }
  return { pairs, single };
}
/** Reads an amount as people type it: 1 200, R1,200.50 or 12,50. */
export const typed = (v: string) => Math.max(0, Number(v.replace(/[\sR]/gi, "").replace(/,(\d{1,2})$/, ".$1").replace(/,/g, "")) || 0);
/** How many sales pay for everything in a month. Nothing when each sale leaves too little. */
export function salesNeeded(v: { price: number; cost: number; fixed: number; pay: number; days?: number }) {
  const left = v.price - v.cost, all = v.fixed + v.pay;
  if (!(v.price > 0) || left <= 0) return { left, month: null, day: null };
  const month = Math.ceil(all / left - 1e-9);
  return { left, month, day: Math.ceil(month / (v.days ?? 24)) };
}
