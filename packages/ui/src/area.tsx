"use client";
import Link from "./link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useEffect, useRef, useState } from "react";
import type { Field, Row } from "@afrivexis/shared";
import { Act, Modal, useApp } from "./client";
import { Form } from "./form";
import { Icon } from "./icon";
import { BASE } from "./lib/places";
import { initials, SignOut } from "./sign-out";
import { Empty } from "./ui";

export type NavItem = { href: string; label: string; group?: string; count?: number; icon?: string };
type AreaProps = { title: ReactNode; nav: NavItem[]; children: ReactNode; top?: ReactNode; /** One icon for each group of pages. */ icons?: Record<string, string>; /** The admin panel, with a navy menu. */ desk?: boolean };
const SHORT = 18; // a longer menu keeps the groups closed that nobody is working in
/**
 * A signed-in area. The menu is fixed to the left edge, so only the page moves; on a phone it opens from a button.
 * The way out is always at its foot. Anything else in the window makes room for the menu with the class `beside`.
 */
export function Area({ title, nav, children, top, icons = {}, desk }: AreaProps) {
  const path = usePathname(), { me } = useApp(), [openOn, setOpenOn] = useState<string | null>(null), [turned, turn] = useState<Record<string, boolean>>({}), open = openOn === path;
  const here = nav.filter((n) => { const at = n.href.split("?")[0]; return path === at || path.startsWith(`${at}/`); }).sort((a, b) => b.href.length - a.href.length)[0];
  const list = useRef<HTMLElement>(null), at = here?.href;
  // Bring the open page into view inside the menu, without moving the page itself.
  useEffect(() => {
    const box = list.current, now = box?.querySelector<HTMLElement>("[aria-current=page]");
    if (!box || !now) return;
    const b = box.getBoundingClientRect(), n = now.getBoundingClientRect();
    if (n.top < b.top) box.scrollTop -= b.top - n.top + 8;
    else if (n.bottom > b.bottom) box.scrollTop += n.bottom - b.bottom + 8;
  }, [at]);
  const groups = [...new Set(nav.map((n) => n.group ?? ""))], look = desk ? DESK : HOME;
  const item = (n: NavItem) => <li key={n.href}><Link href={n.href} aria-current={here?.href === n.href ? "page" : undefined} className={`flex min-h-10 items-center gap-3 rounded-[9px] px-3 py-2 text-[.95rem] ${look.item}`}>{n.icon && <Icon name={n.icon} className="size-5 opacity-80" />}<span className="min-w-0 grow">{n.label}</span>{!!n.count && <span className={`rounded-full px-2 text-[.8rem] font-semibold tabular-nums ${look.count}`}>{n.count}</span>}</Link></li>;
  return <div className={`area min-h-[calc(100dvh-4rem)] beside bg-mist`}>
    <aside className={`lg:fixed lg:bottom-0 lg:left-0 lg:top-16 lg:z-30 lg:w-[var(--menu)] ${desk ? "on-navy bg-navy text-white" : "border-b border-line bg-surface lg:border-b-0 lg:border-r"}`}><div className="flex flex-col px-3 py-3 lg:h-full lg:py-4">
      <div className="flex items-center gap-3 px-2"><span aria-hidden="true" className={`font-head flex size-10 shrink-0 items-center justify-center rounded-[10px] font-semibold ${desk ? "bg-gold text-on-gold" : "bg-navy text-white"}`}>{initials(typeof title === "string" ? title : me?.display_name)}</span><div className="min-w-0 grow"><div className="font-head truncate font-semibold leading-tight">{title}</div>{here && <div className={`truncate text-[.875rem] lg:hidden ${look.quiet}`}>{here.label}</div>}</div>
        <button type="button" className={`inline-flex min-h-11 items-center gap-2 rounded-[9px] border px-3 text-[.925rem] font-semibold lg:hidden ${desk ? "border-white/40" : "border-edge"}`} aria-expanded={open} aria-controls="area" onClick={() => setOpenOn(open ? null : path)}><Icon name={open ? "close-outline" : "menu-outline"} className="size-5" />{open ? "Close" : "Pages"}</button></div>
      <div id="area" className={`min-h-0 grow flex-col lg:flex ${open ? "flex" : "hidden"}`}>{top && <div className="mt-3 px-1">{top}</div>}
        <nav ref={list} aria-label="Area" className="slim mt-3 min-h-0 grow lg:overflow-y-auto lg:overscroll-contain">{groups.map((g) => {
          const list = nav.filter((n) => (n.group ?? "") === g); if (!g) return <ul key="" className="mb-2 space-y-0.5">{list.map(item)}</ul>;
          const wide = nav.length <= SHORT, shown = turned[g] ?? (wide || here?.group === g), waits = list.reduce((n, x) => n + (x.count ?? 0), 0), id = `area-${g.replace(/\W+/g, "-")}`;
          return <div key={g} className="mb-1">{wide ? <h2 className={`px-3 pb-1 pt-2 !font-sans !text-[.85rem] !tracking-normal ${look.quiet}`}>{g}</h2> : <h2 className="!font-sans !text-[.95rem] !tracking-normal"><button type="button" className={`flex min-h-10 w-full items-center gap-3 rounded-[9px] px-3 py-2 text-left font-medium ${look.item}`} aria-expanded={shown} aria-controls={id} onClick={() => turn({ ...turned, [g]: !shown })}>{icons[g] && <Icon name={icons[g]} className="size-5 opacity-80" />}<span className="grow">{g}</span>{!shown && !!waits && <span className={`rounded-full px-2 text-[.8rem] font-semibold tabular-nums ${look.count}`}>{waits}<span className="sr-only"> waiting</span></span>}<Icon name="chevron-down-outline" className={`size-4 opacity-70 transition-transform ${shown ? "rotate-180" : ""}`} /></button></h2>}
            <ul id={id} hidden={!shown} className={`space-y-0.5 ${wide ? "" : `mb-2 ml-[1.35rem] mt-0.5 border-l pl-2 ${look.edge}`}`}>{list.map(item)}</ul></div>; })}</nav>
        {me && <div className={`mt-2 border-t pt-2 ${look.edge}`}><SignOut className={`flex min-h-11 w-full items-center gap-3 rounded-[9px] px-3 text-left text-[.95rem] font-medium ${look.item}`} /></div>}</div></div></aside>
    <div className="area-body mx-auto w-full min-w-0 max-w-[86rem] px-4 py-6 sm:px-6 lg:px-9 lg:py-8">{children}</div></div>;
}
const HOME = { item: "hover:bg-sky aria-[current=page]:bg-sky aria-[current=page]:font-semibold aria-[current=page]:text-head", count: "bg-gold text-on-gold", quiet: "text-soft", edge: "border-line" };
const DESK = { item: "text-[#dbe4f5] hover:bg-white/10 aria-[current=page]:bg-white/15 aria-[current=page]:font-semibold aria-[current=page]:text-white", count: "bg-gold text-on-gold", quiet: "text-[#b9c7e6]", edge: "border-white/20" };
/** The top of a home page: who or what this is, and the few things people come here to do. */
export function Hero({ title, over, children, quick = [] }: { title: string; over?: ReactNode; children?: ReactNode; quick?: [href: string, label: string, icon: string][] }) {
  return <header className="on-navy relative isolate mb-6 overflow-hidden rounded-[18px] bg-navy px-5 pb-9 pt-6 text-white sm:px-7">{over && <p className="text-[.95rem] text-[#dbe4f5]" suppressHydrationWarning>{over}</p>}<h1 className="!text-[1.8rem]">{title}</h1>{children && <p className="mt-1 max-w-2xl text-[#dbe4f5]">{children}</p>}
    {!!quick.length && <ul className="mt-5 flex flex-wrap gap-2.5">{quick.map(([href, label, icon]) => <li key={href}><Link href={href} className="inline-flex min-h-11 items-center gap-2 rounded-[10px] border border-white/30 px-3.5 font-medium hover:border-gold hover:bg-white/10"><Icon name={icon} className="size-5 text-gold" />{label}</Link></li>)}</ul>}<div aria-hidden="true" className="weave absolute inset-x-0 bottom-0" /></header>;
}
/** An admin account has one home: the admin panel. */
function ToAdmin() { useEffect(() => { location.replace(`${BASE.admin}/admin`); }, []); return <div className="wrap py-16"><Empty title="Opening the admin panel" /></div>; }
export function Gate({ children }: { children: (me: Row) => ReactNode }) {
  const { me, signedIn, place } = useApp(), path = usePathname();
  if (signedIn === false) return <div className="wrap py-16"><Empty title="Please sign in to see this"><Link className="btn btn-main mt-3" href={`/sign-in?next=${encodeURIComponent(path)}`}>Sign in</Link></Empty></div>;
  if (!me) return <div className="wrap py-10"><div className="skeleton h-10 w-60" /><div className="skeleton mt-6 h-40" /></div>;
  if (me.account_kind === "staff" && place !== "admin" && /^\/(account|portal)$/.test(path)) return <ToAdmin />;
  if (me.account_kind === "staff" && place !== "admin") return <div className="wrap py-16"><Empty title="This is an admin account"><p>It is only for running Afrivexis. To use Afrivexis as a customer, business or investor, sign out and join with another email address.</p><Link className="btn btn-main mt-3" href="/admin">Open the admin panel</Link></Empty></div>;
  return <>{children(me)}</>;
}
export function Head({ title, intro, children }: { title: string; intro?: ReactNode; children?: ReactNode }) { return <div className="mb-6 flex flex-wrap items-end justify-between gap-4"><div className="max-w-2xl"><h1 className="!text-[1.6rem]">{title}</h1>{intro && <p className="mt-1.5 text-soft">{intro}</p>}</div>{children && <div className="flex flex-wrap gap-2">{children}</div>}</div>; }

/** Opens a form in a window. The most common way to add or change one thing. */
export function FormButton({ label, title, fields, start, send, submit, done, className = "btn btn-line btn-small", wide, note, children }: { label: string; title?: string; fields: Field[]; start?: Row; send: (v: Row, all: Row) => Promise<unknown>; submit?: string; done?: string; className?: string; wide?: boolean; note?: ReactNode; children?: (v: Row, set: (k: string, x: unknown) => void) => ReactNode }) {
  const [open, set] = useState(false);
  return <><button type="button" className={className} onClick={() => set(true)}>{label}</button><Modal open={open} onClose={() => set(false)} title={title ?? label} wide={wide}>{note && <div className="mb-4">{note}</div>}<Form oneColumn={!wide} fields={fields} start={start} submit={submit} done={done} send={async (v, all) => { await send(v, all); set(false); }}>{children}</Form></Modal></>;
}
/** A list whose rows can be added, changed and removed. */
export function Crud({ title, items, fields, path, reload, row, can = true, empty, add = "Add", start, intro, wide, remove = true, more }: { title?: string; items: Row[]; fields: Field[]; path: string; reload: () => void; row: (x: Row) => ReactNode; can?: boolean; empty: string; add?: string; start?: Row; intro?: string; wide?: boolean; remove?: boolean; more?: (x: Row) => ReactNode }) {
  const { api } = useApp();
  return <section className="mb-10"><div className="mb-3 flex flex-wrap items-center justify-between gap-3">{title ? <div><h2>{title}</h2>{intro && <p className="text-soft">{intro}</p>}</div> : <span />}{can && <FormButton label={add} wide={wide} fields={fields} start={start} done="Saved." send={async (v) => { await api(path, { method: "POST", body: v }); reload(); }} />}</div>
    {items.length ? <ul className="rows">{items.map((x) => <li key={x.id} className="flex flex-wrap items-start justify-between gap-3 py-3.5"><div className="min-w-0 flex-1 basis-64">{row(x)}</div>{can && <div className="flex gap-2"><FormButton label="Edit" wide={wide} fields={fields} start={x} done="Saved." send={async (v) => { await api(`${path}/${x.id}`, { method: "PUT", body: v }); reload(); }} />{remove && <Act className="btn btn-bad btn-small" confirm={{ title: "Remove this?", text: "You cannot undo this.", yes: "Remove" }} done="Removed." run={async () => { await api(`${path}/${x.id}`, { method: "DELETE" }); reload(); }}>Remove</Act>}</div>}{more?.(x)}</li>)}</ul> : <Empty title={empty} />}</section>;
}
