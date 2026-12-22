const LOCALE = "en-ZA";
export const day = (v?: string | null) => v ? new Date(v.length === 10 ? `${v}T12:00:00Z` : v).toLocaleDateString(LOCALE, { day: "numeric", month: "short", year: "numeric" }) : "Not stated";
export const moment = (v?: string | null, tz?: string) => v ? new Date(v).toLocaleString(LOCALE, { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: tz || undefined }) : "Not stated";
export function money(v?: number | string | null, currency?: string | null) {
  if (v === null || v === undefined || v === "") return "Not stated";
  const n = Number(v);
  try { return new Intl.NumberFormat(LOCALE, { style: "currency", currency: currency || "ZAR", maximumFractionDigits: n % 1 ? 2 : 0 }).format(n); } catch { return `${currency ?? ""} ${n}`.trim(); }
}
export const count = (n: number | string) => new Intl.NumberFormat(LOCALE).format(Number(n));
export const plural = (n: number, one: string, many = `${one}s`) => `${count(n)} ${n === 1 ? one : many}`;
export function daysLeft(v?: string | null, now = Date.now()): { text: string; soon: boolean; past: boolean } | null {
  if (!v) return null;
  const ms = new Date(v).getTime() - now, d = Math.floor(ms / 86400000);
  if (ms <= 0) return { text: "Closed", soon: false, past: true };
  if (d < 1) return { text: `Closes in ${Math.max(1, Math.floor(ms / 3600000))} h`, soon: true, past: false };
  return { text: d === 1 ? "1 day left" : `${d} days left`, soon: d <= 7, past: false };
}
/** Turns a code such as `not_won` into words. */
export const words = (s?: string | null) => s ? (s.charAt(0).toUpperCase() + s.slice(1)).replace(/_/g, " ") : "";
/** For a `datetime-local` field: local time with its offset added when sent. */
export const toLocalInput = (v?: string | null) => { if (!v) return ""; const d = new Date(v); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16); };
export const fromLocalInput = (v: string) => v ? new Date(v).toISOString() : null;
