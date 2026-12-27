import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { FIRST_JOB, type Row } from "@afrivexis/shared";
import Link from "../link";
import { Note, PageHead } from "../ui";
import { need } from "../lib/server";

/** What a project needs, open to everyone and to search engines. The companies behind it are for members, because they are asked in the name of a business. */
type P = { params?: Promise<{ kind?: string }>; searchParams?: Promise<{ job?: string }> };
export async function generateMetadata({ params }: P): Promise<Metadata> {
  const kind = (await params)?.kind;
  if (!kind) return { title: "Plan a project", description: "Say what you will build or start. See the materials, machines and people it usually needs, and find African companies that can supply them.", alternates: { canonical: "/project" } };
  const l = (await need("/supply-lists")).lists.find((x: Row) => x.code === kind); if (!l) notFound();
  return { title: `What you need: ${l.title.toLowerCase()}`, description: `Materials, machines and services for this kind of project: ${l.items.slice(0, 6).map((i: Row) => i.title.toLowerCase()).join(", ")} and more. With steps for a first job.`, alternates: { canonical: `/project/${kind}` } };
}
export default async function ProjectPage({ params, searchParams }: P) {
  const kind = (await params)?.kind, job = String((await searchParams)?.job ?? "").trim().slice(0, 500);
  const d = await need(`/supply-lists${job ? `?q=${encodeURIComponent(job)}` : ""}`), list: Row | undefined = d.lists.find((x: Row) => x.code === (kind ?? d.best));
  if (kind && !list) notFound();
  const groups: string[] = [...new Set<string>((list?.items ?? []).map((i: Row) => i.group))], start = `/portal/project?job=${encodeURIComponent(job || list?.title || "")}`;
  return <div className="wrap max-w-5xl py-8"><PageHead back={kind ? { href: "/project", label: "Plan a project" } : undefined} title={kind ? `What you need: ${list!.title.toLowerCase()}` : "What do you want to build or start?"} intro="Get a list of what it takes, steps to follow, and real companies that can supply it." />
    {!kind && <form action="/project" className="grid items-end gap-4 rounded-[14px] bg-mist p-4 sm:grid-cols-[1fr_auto]"><div><label htmlFor="job" className="block font-semibold">Say it in your own words</label><input id="job" name="job" className="field mt-1.5" maxLength={500} required minLength={3} defaultValue={job} placeholder="I won a tender to build a new road" /></div><button className={`btn ${list ? "btn-line" : "btn-main"}`}>Show what I need</button></form>}
    {job && !list && <div className="mt-6"><Note title="We could not tell which kind of project this is">Choose one below, or make your own list after you sign in.</Note></div>}
    {list && <section className="mt-8" aria-live="polite">{!kind && <h2>{list.title}</h2>}<p className="mt-1 max-w-[42rem] text-soft">What this kind of project usually needs. It is a starting list. The amounts come from your plans and your engineer.</p>
      <div className="mt-5 grid gap-6 sm:grid-cols-2">{groups.map((g) => <div key={g} className="box"><h3>{g}</h3><ul className="mt-2 list-disc pl-5">{list.items.filter((i: Row) => i.group === g).map((i: Row) => <li key={i.title}>{i.title}{i.can_hire && <span className="text-soft">, to buy or hire</span>}</li>)}</ul></div>)}</div>
      <div className="mt-6 flex flex-wrap items-center gap-4"><Link className="btn btn-gold" href={start}>Find companies that can supply this</Link><p className="text-soft">Free. You choose who hears from you.</p></div></section>}
    <section className="mt-10"><h2>{list ? "Other projects" : "Or choose a project"}</h2><ul className="mt-3 flex flex-wrap gap-2">{d.lists.filter((x: Row) => x !== list).map((x: Row) => <li key={x.code}><Link className="btn btn-line btn-small" href={`/project/${x.code}`}>{x.title}</Link></li>)}</ul></section>
    <section className="mt-10"><h2>Your first big job, step by step</h2><ol className="rows mt-2">{FIRST_JOB.map((x, i) => <li key={x.title} className="flex gap-4 py-4"><span aria-hidden className="font-head flex size-9 shrink-0 items-center justify-center rounded-full bg-navy font-semibold text-white">{i + 1}</span><p><strong className="block">{x.title}</strong>{x.text}</p></li>)}</ol><p className="mt-3 text-soft">This is general advice. Your contract and the law of the country decide.</p></section></div>;
}
