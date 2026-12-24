import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import type { PageOf } from "@afrivexis/shared";
import { Icon, Tile } from "@afrivexis/ui/icon";
import { OppRow } from "@afrivexis/ui/lists";
import { OfficialPlaces } from "@afrivexis/ui/official";
import { Prose } from "@afrivexis/ui/markdown";
import { Empty, PageHead } from "@afrivexis/ui/ui";
import { maybe, meta, need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Young people", description: "Bursaries, learnerships, first jobs and funding for first businesses, for people aged 18 and over.", alternates: { canonical: "/youth" } };
export default async function Youth() {
  const [l, page, m] = await Promise.all([need<PageOf>("/opportunities?group=youth&size=12"), maybe("/content/page/young-people", { body: "" }), meta()]);
  return <div className="wrap py-8"><PageHead title="For young people" intro="Scholarships, learnerships, first jobs and first businesses. You need to be 18 or older to have an account." />
    <ul className="mb-8 grid gap-3 sm:grid-cols-3">{[["/opportunities?category=funding&type=scholarship", "Scholarships and bursaries", "school-outline"], ["/opportunities?category=work", "Jobs, internships and learnerships", "briefcase-outline"], ["/opportunities?category=funding&group=youth", "Money for a first business", "rocket-outline"]].map(([h, t, icon]) => <li key={h}><Link href={h} className="font-head flex h-full items-center gap-3 rounded-[14px] bg-navy px-5 py-5 font-semibold text-white hover:bg-press"><Icon name={icon} className="size-7 text-gold" />{t}</Link></li>)}</ul>
    <Link href="/future" className="card card-link mb-8 flex items-center gap-4"><Tile big icon="footsteps-outline" look="gold" /><span><span className="font-head block text-[1.15rem] font-semibold text-head">Shape your future</span><span className="text-soft">Lessons on work, business, character and hard days, and a wall you build one brick a day.</span></span></Link>
    <div className="grid gap-10 lg:grid-cols-[1.3fr_1fr]"><section><h2 className="mb-4">Set aside for young people</h2>{l.items.length ? <ul className="rows">{l.items.map((o) => <OppRow key={o.id} o={o} regions={m.regions} />)}</ul> : <><Empty title="Nothing open today" /><OfficialPlaces kind="youth" /></>}</section><section><Prose>{page.body}</Prose></section></div></div>;
}
