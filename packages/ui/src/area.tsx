"use client";
import Link, { useGo } from "./link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useState } from "react";
import type { Field, Row } from "@afrivexis/shared";
import { Act, Modal, useApp } from "./client";
import { Form } from "./form";
import { Empty } from "./ui";

export type NavItem = { href: string; label: string; group?: string; count?: number };
/** A signed-in area: menu on the side, or a picker on a phone. */
export function Area({ title, nav, children, top }: { title: ReactNode; nav: NavItem[]; children: ReactNode; top?: ReactNode }) {
  const path = usePathname(), go = useGo();
  const here = nav.filter((n) => path === n.href || path.startsWith(`${n.href}/`)).sort((a, b) => b.href.length - a.href.length)[0]?.href;
  const groups = [...new Set(nav.map((n) => n.group ?? ""))];
  return <div className="wrap grid gap-x-10 py-6 lg:grid-cols-[14rem_minmax(0,1fr)]">
    <aside className="mb-6 lg:mb-0"><div className="font-head mb-3 text-[1.05rem] font-semibold">{title}</div>{top}
      <label className="block lg:hidden"><span className="sr-only">Go to</span><select className="field" value={here ?? ""} onChange={(e) => go(e.target.value)}>{!here && <option value="">Go to</option>}{groups.map((g) => { const items = nav.filter((n) => (n.group ?? "") === g).map((n) => <option key={n.href} value={n.href}>{n.label}{n.count ? ` (${n.count})` : ""}</option>); return g ? <optgroup key={g} label={g}>{items}</optgroup> : items; })}</select></label>
      <nav aria-label="Area" className="hidden lg:sticky lg:top-20 lg:block lg:max-h-[calc(100dvh-6rem)] lg:overflow-y-auto">{groups.map((g) => <div key={g} className="mb-3">{g && <h2 className="px-3 py-1 text-[.925rem] text-soft">{g}</h2>}<ul>{nav.filter((n) => (n.group ?? "") === g).map((n) => <li key={n.href}><Link href={n.href} aria-current={here === n.href ? "page" : undefined} className="flex justify-between gap-2 rounded-[8px] px-3 py-2 hover:bg-sky aria-[current=page]:bg-navy aria-[current=page]:font-semibold aria-[current=page]:text-white">{n.label}{!!n.count && <span className="tabular-nums">{n.count}</span>}</Link></li>)}</ul></div>)}</nav></aside>
    <div className="min-w-0">{children}</div></div>;
}
export function Gate({ children }: { children: (me: Row) => ReactNode }) {
  const { me, signedIn, place } = useApp(), path = usePathname();
  if (signedIn === false) return <div className="wrap py-16"><Empty title="Please sign in to see this"><Link className="btn btn-main mt-3" href={`/sign-in?next=${encodeURIComponent(path)}`}>Sign in</Link></Empty></div>;
  if (!me) return <div className="wrap py-10"><div className="skeleton h-10 w-60" /><div className="skeleton mt-6 h-40" /></div>;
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
