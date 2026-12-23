import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import type { PageOf } from "@afrivexis/shared";
import { OppRow } from "@afrivexis/ui/lists";
import { Note, PageHead } from "@afrivexis/ui/ui";
import { maybe, meta, need, NONE } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "For governments", description: "Help tenders, scholarships, grants and development projects reach more people. Your official notice stays the source.", alternates: { canonical: "/governments" } };
export default async function Governments() {
  await need("/meta");
  const [l, m] = await Promise.all([maybe<PageOf>("/opportunities?size=30&sort=newest", NONE), meta()]), official = l.items.filter((o) => o.official).slice(0, 5);
  return <div className="wrap max-w-5xl py-8"><PageHead title="Help your official notices reach everyone" intro="Afrivexis adds reach. It does not replace your tender portal, gazette or application process."><Link className="btn btn-main" href="/orgs/new">Add your government body</Link></PageHead>
    <Note title="Your official notice stays the source">Every notice links to your official website, and people apply through your official process. Afrivexis never receives bids or applications for you.</Note>
    <section className="mt-10"><h2>What you can share</h2><p className="mt-2 max-w-2xl">Tenders and quotations, scholarships and bursaries, grants, jobs and learnerships, training, and development projects. People see them by province, sector and who they are set aside for, on a phone and with little data.</p></section>
    <section className="mt-8"><h2>How it works</h2><ol className="rows mt-3">{[["We confirm your body", "A staff member checks your official website, your office and your authority to post. The confirmation has an end date."], ["You choose how to share", "Fill in a form, upload a spreadsheet, or connect your own system."], ["People find it", "Your notice carries an “Official publisher” label. People who follow that sector or place get an alert."], ["Changes reach them too", "When you change a date or cancel, everyone who saved it is told. You can also publish who won."]].map(([h, t], i) => <li key={h} className="flex gap-4 py-4"><span aria-hidden className="font-head flex size-9 shrink-0 items-center justify-center rounded-full bg-navy font-semibold text-white">{i + 1}</span><p><strong className="block">{h}</strong>{t}</p></li>)}</ol></section>
    {!!official.length && <section className="mt-10"><h2 className="mb-4">Recent official notices</h2><ul className="rows">{official.map((o) => <OppRow key={o.id} o={o} regions={m.regions} />)}</ul></section>}
    <p className="mt-8">Want to try it with one department first? <Link className="link" href="/contact?topic=partnership">Talk to us</Link>.</p></div>;
}
