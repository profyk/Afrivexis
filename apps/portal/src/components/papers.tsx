"use client";
import { useState, type ReactNode } from "react";
import { day, type Field, type Row } from "@afrivexis/shared";
import { FormButton } from "@afrivexis/ui/area";
import { useApp } from "@afrivexis/ui/client";
import { FilePick } from "@afrivexis/ui/files";
import { Icon } from "@afrivexis/ui/icon";
import Link from "@afrivexis/ui/link";
import { Badge, Out, Status } from "@afrivexis/ui/ui";

/** One step on the way to a public advert: its name, where it stands, whether it is done, and the page to do it on, or a button that does it here. */
export type Step = [title: string, text: string, done: boolean, to: string | ReactNode];
export const StepList = ({ steps }: { steps: Step[] }) => <ol className="rows mb-10">{steps.map(([h, text, ok, to], i) => <li key={h} className="flex flex-wrap items-center gap-4 py-4"><span aria-hidden className={`font-head flex size-9 shrink-0 items-center justify-center rounded-full font-semibold ${ok ? "bg-goodbg text-good" : "bg-navy text-white"}`}>{ok ? <Icon name="checkmark-outline" className="size-5" /> : i + 1}</span><p className="min-w-0 flex-1 basis-60"><strong className="block">{h}{ok && <span className="sr-only">, done</span>}</strong>{text}</p>{!ok && (typeof to === "string" ? <Link className="btn btn-line btn-small" href={to}>Open your page</Link> : to)}</li>)}</ol>;
/** `page` is the part of the address for this kind of work, here and in the backend. `about` says in words which work a paper is for. */
type Props = { org: string; page: string; can: boolean; reload: () => void; about: (n: Row) => string };
/** The papers the law asks for: first those this company needs for what it added, then the others. */
export function PaperList({ needs, title, others, ...p }: Props & { needs: Row[]; title: string; others: string }) {
  const used = needs.filter((n) => n.used), rest = needs.filter((n) => !n.used);
  return <>{!!used.length && <section className="mb-10"><h2>{title}</h2><p className="mt-1 text-soft">Clients see that a paper is confirmed, and until when. Numbers, files and your words stay private.</p><ul className="rows mt-3">{used.map((n) => <Paper key={n.code} n={n} {...p} />)}</ul></section>}
    {!!rest.length && <details open={!used.length || undefined}><summary className="inline-block py-1.5 font-semibold text-blue">{used.length ? others : "Which papers will we ask for?"}</summary><ul className="rows mt-2">{rest.map((n) => <Paper key={n.code} n={n} {...p} />)}</ul></details>}</>;
}
function Paper({ n, org, can, reload, page, about }: Props & { n: Row }) {
  const { api } = useApp(), [files, setFiles] = useState<string[]>([]), p: Row | null = n.paper, ended = p?.status === "confirmed" && p.expired;
  const fields: Field[] = [
    ...(n.may_not_apply ? [{ name: "not_ours", label: "This does not apply to us", kind: "check" as const, help: "Say why below. We check this too." }] : []),
    { name: "details", label: "Your answer", kind: "long", required: true, max: 2000, help: n.ask }, { name: "number", label: "Number on the paper", max: 200, when: (v) => !v.not_ours }, { name: "valid_until", label: "Valid until", kind: "date", when: (v) => !v.not_ours }];
  const start = p ? { not_ours: !p.applies, details: p.details, number: p.number, valid_until: p.status === "waiting" ? p.valid_until : null } : {};
  return <li className="flex flex-wrap items-start justify-between gap-3 py-4"><div className="min-w-0 flex-1 basis-72"><p className="flex flex-wrap items-center gap-2 font-semibold">{n.title}{n.confirmed_until && <Badge tone="good">Confirmed until {day(n.confirmed_until)}</Badge>}{n.waiting && <Status value="waiting" />}{p?.status === "refused" && <Status value="refused" />}{ended && !n.waiting && <Badge tone="bad">Expired</Badge>}{!n.confirmed_until && !n.waiting && !p && n.used && <Badge tone="warn">Needed</Badge>}</p>
    <p className="text-soft">{about(n)}</p>{p?.note && p.status !== "waiting" && <p className="mt-1">Our note: {p.note}</p>}
    {n.law ? <details className="mt-1"><summary className="inline-block py-1 text-blue">Why we ask</summary><p className="mt-1 max-w-[42rem]">{n.law} <Out href={n.source_url}>Read the official source</Out></p></details> : <p className="mt-1 text-soft">We are reading this rule again.</p>}</div>
    {can && <FormButton label={n.waiting ? "Change what you sent" : p ? "Send a new one" : "Send this paper"} title={n.title} fields={fields} start={start} submit="Send for checking" done="Sent. A person looks at it and tells you." send={async ({ not_ours, ...v }) => { await api(`/organisations/${org}/${page}/papers/${n.code}`, { method: "PUT", body: { ...v, applies: !not_ours, file_id: files[0] ?? (n.waiting ? p?.file_id : null) } }); setFiles([]); reload(); }}>{() => <FilePick org={org} purpose="verification" value={files} onChange={(x) => setFiles(x.slice(-1))} label="A copy of the paper, if you have one" />}</FormButton>}</li>;
}
