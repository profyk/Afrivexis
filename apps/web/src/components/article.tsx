import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { countryName, day, moment, plural, type PageOf, type Row } from "@afrivexis/shared";
import { Flag } from "@afrivexis/ui/flag";
import { need } from "@afrivexis/ui/lib/server";
import { Prose } from "@afrivexis/ui/markdown";
import { Report, Share } from "@afrivexis/ui/report";
import { Badge, Empty, Note, Out, PageHead, Pager } from "@afrivexis/ui/ui";

export const HOME: Record<string, [string, string]> = { lesson: ["learn", "Lessons"], guide: ["guides", "Guides and reports"], country: ["guides", "Guides and reports"], sector: ["guides", "Guides and reports"], report: ["reports", "Reports"], help: ["help", "Help"], legal: ["legal", "Legal information"], page: ["p", "Afrivexis"] };
const load = (kind: string, slug: string, version?: string) => need(`/content/${kind}/${encodeURIComponent(slug)}${version ? `?version=${encodeURIComponent(version)}` : ""}`);
export async function articleMeta(kind: string, slug: string): Promise<Metadata> { const a = await load(kind, slug); return { title: a.seo_title ?? a.title, description: a.seo_description ?? a.summary, alternates: { canonical: `/${HOME[kind][0]}/${a.slug}` } }; }

export async function Article({ kind, slug, version, children }: { kind: string; slug: string; version?: string; children?: (a: Row) => React.ReactNode }) {
  const a = await load(kind, slug, version);
  const [path, label] = HOME[kind], legal = kind === "legal";
  return <article className="wrap max-w-4xl py-8"><PageHead back={kind === "page" ? undefined : { href: path === "reports" ? "/guides" : `/${path}`, label }} title={a.title} intro={a.summary} />
    <div className="mb-6 flex flex-wrap items-center gap-2 text-soft">{a.minutes && <span>{plural(a.minutes, "minute")} to read.</span>}{a.country_code && <Badge tone="info"><Flag code={a.country_code} className="!h-3 !w-4" />{countryName(a.country_code)}</Badge>}{legal && <span>Version {a.version}{a.effective_on ? `, in force from ${day(a.effective_on)}` : ""}</span>}{a.last_reviewed_on && <span>Last reviewed {day(a.last_reviewed_on)}{a.reviewer ? ` by ${a.reviewer}` : ""}.</span>}{a.confidence && <Badge>Confidence: {a.confidence}</Badge>}</div>
    {a.needs_legal_review && <div className="mb-6"><Note tone="warn" title={legal ? "Draft, waiting for a lawyer" : "Waiting for a specialist check"}>{legal ? "This text describes how Afrivexis plans to work. A lawyer has not approved it yet." : "Confirm each step with the official authority before you act."}</Note></div>}
    {a.locked ? <Empty title="Sign in to read this"><p><Link className="btn btn-main mt-2" href={`/sign-in?next=/${path}/${a.slug}`}>Sign in</Link></p></Empty> : <Prose>{a.body}</Prose>}
    {children?.(a)}
    {[["How this was made", a.methodology], ["Assumptions", a.assumptions], ["What it cannot tell you", a.limitations]].filter(([, x]) => x).map(([h, x]) => <section key={h} className="mt-8"><h2>{h}</h2><p className="mt-2 max-w-[42rem] whitespace-pre-line">{x}</p></section>)}
    {!!a.sources?.length && <section className="mt-8"><h2>Sources</h2><ul className="mt-2 space-y-1.5">{a.sources.map((s: Row) => <li key={s.url ?? s.title}><Out href={s.url}>{s.title}</Out>{s.publisher && `, ${s.publisher}`}{s.accessed_on && <span className="text-soft"> Opened {day(s.accessed_on)}</span>}</li>)}</ul></section>}
    <div className="mt-10 flex flex-wrap gap-5 border-t border-line pt-5"><Share title={a.title} />{!legal && <Report type="article" id={a.id} label="Something is wrong here" />}<span className="text-soft">Updated {moment(a.updated_at)}</span></div>
  </article>;
}
export async function ArticleList({ list, href }: { list: PageOf; href: (p: number) => string }) {
  return <><ul className="rows">{list.items.map((a) => <li key={a.id} className="py-4 first:pt-0"><h3><Link className="hover:underline" href={`/${HOME[a.kind][0]}/${a.slug}`}>{a.title}</Link></h3><p className="text-soft">{a.summary}</p>{a.last_reviewed_on && <p className="text-[.925rem] text-soft">Reviewed {day(a.last_reviewed_on)}</p>}</li>)}</ul><Pager page={list.page} size={list.size} total={list.total} href={href} /></>;
}
