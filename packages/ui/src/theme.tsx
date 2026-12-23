"use client";
import { useSyncExternalStore } from "react";
import { useApp } from "./client";
import { Icon } from "./icon";

export const keep = (k: string, v: string) => { document.cookie = `${k}=${v}; path=/; max-age=31536000; samesite=lax${location.protocol === "https:" ? "; secure" : ""}`; };
/** "auto" follows the device. The choice is a cookie, so the server sends the right colours at once and no page flashes. */
type Theme = "auto" | "light" | "dark";
const watchers = new Set<() => void>(), watch = (f: () => void) => { watchers.add(f); return () => { watchers.delete(f); }; };
const now = () => (document.documentElement.dataset.theme ?? "auto") as Theme;
function set(x: Theme) { if (x === "auto") delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = x; keep("theme", x); watchers.forEach((f) => f()); }
export function ThemePick() {
  const { t } = useApp(), theme = useSyncExternalStore(watch, now, () => "auto" as Theme);
  return <label className="flex items-center gap-3">{t("theme.label")}<select className="field w-auto text-ink" value={theme} onChange={(e) => set(e.target.value as Theme)}>{(["auto", "light", "dark"] as const).map((x) => <option key={x} value={x}>{t(`theme.${x}`)}</option>)}</select></label>;
}
/** One press changes to the other colours. */
export function ThemeButton({ className = "", wide }: { className?: string; wide?: boolean }) {
  const flip = () => { const theme = now(); set((theme === "auto" ? matchMedia("(prefers-color-scheme: dark)").matches : theme === "dark") ? "light" : "dark"); }, words = wide ? "" : "sr-only";
  return <button type="button" onClick={flip} className={`${wide ? "w-full text-left" : "inline-flex size-11 items-center justify-center rounded-[8px] hover:bg-sky"} ${className}`}><span className="flex items-center gap-2 dark:hidden"><Icon name="moon-outline" className="size-5" /><span className={words}>Change to dark mode</span></span><span className="hidden items-center gap-2 dark:flex"><Icon name="sunny-outline" className="size-5" /><span className={words}>Change to light mode</span></span></button>;
}
