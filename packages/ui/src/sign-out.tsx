"use client";
import { useEffect, useRef, useState } from "react";
import { useApp } from "./client";
import type { Item } from "./header";
import { Icon } from "./icon";
import { supabase } from "./lib/supabase";
import Link from "./link";

export const initials = (name?: string) => (name ?? "").split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "A";
/** Ends the session on this device only. Other devices are under Security. */
export function SignOut({ className = "" }: { className?: string }) {
  const { t } = useApp(), [busy, set] = useState(false);
  return <button type="button" className={className} disabled={busy} aria-label={`${t("auth.sign_out")}, on this device`} onClick={async () => { set(true); try { await supabase().auth.signOut({ scope: "local" }); } finally { location.assign("/"); } }}><Icon name="log-out-outline" className="size-5 opacity-80" />{t("auth.sign_out")}</button>;
}
/** Who is signed in, at the right of the top bar: their own pages and the way out. */
export function Me({ items }: { items: Item[] }) {
  const { me, signedIn } = useApp(), name = me?.display_name ?? "", [open, set] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: Event) => { if (e instanceof KeyboardEvent ? e.key === "Escape" : !box.current?.contains(e.target as Node)) set(false); };
    addEventListener("keydown", away); addEventListener("pointerdown", away); return () => { removeEventListener("keydown", away); removeEventListener("pointerdown", away); };
  }, [open]);
  if (!signedIn) return null; // the way out is there even when the person's details can't be loaded
  const item = "flex min-h-11 items-center gap-3 rounded-[8px] px-3 py-2 hover:bg-sky";
  return <div ref={box} className="relative"><button type="button" aria-expanded={open} aria-controls="me" className="relative flex min-h-11 items-center gap-2 rounded-full py-1 pl-1 pr-1 hover:bg-sky xl:pr-3" onClick={() => set(!open)}><span className="sr-only">{name ? `Your account, ${name}` : "Your account"}</span><span aria-hidden="true" className="font-head flex size-9 items-center justify-center rounded-full bg-navy text-[.9rem] font-semibold text-white ring-2 ring-gold">{name ? initials(name) : <Icon name="person-outline" className="size-5" />}</span><span aria-hidden="true" className="hidden max-w-36 truncate font-medium xl:block">{name || "Your account"}</span>{!!me?.unread && <span className="absolute left-7 top-0.5 size-3 rounded-full border-2 border-surface bg-gold"><span className="sr-only">New notifications</span></span>}</button>
    {open && <div id="me" className="absolute right-0 top-full z-50 mt-2 max-h-[calc(100dvh-5rem)] w-72 max-w-[calc(100vw-2rem)] overflow-y-auto rounded-[14px] border border-line bg-surface p-2 shadow-xl"><div className="border-b border-line px-3 pb-3 pt-2">{me ? <><p className="font-head truncate font-semibold">{name}</p><p className="truncate text-[.9rem] text-soft">{me.email}</p></> : <p className="text-soft">Loading your details</p>}</div><ul className="py-1">{items.map(([href, l]) => <li key={href}><Link href={href} className={item} onClick={() => set(false)}>{l}</Link></li>)}</ul><div className="border-t border-line pt-1"><SignOut className={`${item} w-full text-left font-semibold`} /></div></div>}</div>;
}
