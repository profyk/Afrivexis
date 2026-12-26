import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import type { Row } from "@afrivexis/shared";
import { PageHead } from "@afrivexis/ui/ui";
import { site } from "@afrivexis/ui/lib/server";
import { Prose } from "@afrivexis/ui/markdown";
import { FounderCard } from "@afrivexis/ui/founder";
import { Signature } from "@afrivexis/ui/signature";
export const metadata: Metadata = { title: "About Afrivexis", alternates: { canonical: "/about" } };
export default async function About() {
  const { fields: f, pages } = await site();
  return <div className="wrap max-w-4xl py-8"><img src="/brand/logo.webp" alt="Afrivexis. Connecting Africa to Opportunity" width={640} height={373} className="skip-low mb-8 h-auto w-full max-w-sm rounded-[14px] dark:bg-white dark:p-5" /><PageHead title="About Afrivexis" /><p className="font-head max-w-3xl text-[1.3rem] font-medium leading-snug text-head">{f["about.story"] ? f["about.tagline"] : f["about.mission"]}</p>
    {f["about.story"] && <div className="mt-8"><Prose>{f["about.story"]}</Prose><Signature>{f["about.closing"]}</Signature></div>}
    <section className="mt-12 grid gap-8 md:grid-cols-2"><div><h2>Our mission</h2><p className="mt-2">{f["about.mission"]}</p></div><div><h2>Our vision</h2><p className="mt-2">{f["about.vision"]}</p></div></section>
    <FounderCard fields={f} />
    <section className="mt-10"><h2>What we promise</h2><ul className="rows mt-2">{(f["about.promises"] ?? []).map((x: Row) => <li key={x.title} className="py-3.5"><strong className="block">{x.title}</strong>{x.text}</li>)}</ul></section>
    <section className="mt-10"><h2>What we do not do</h2><p className="mt-2 max-w-2xl">We do not take bids or applications for governments, hold money, or tell anyone where to invest. We show you the source, tell you what we checked, and help you find the right people.</p></section>
    <p className="mt-8 flex flex-wrap gap-5">{pages.map((p: Row) => <Link key={p.slug} className="link" href={`/p/${p.slug}`}>{p.title}</Link>)}<Link className="link" href="/offices">Our offices</Link><Link className="link" href="/partners">Partners</Link><Link className="link" href="/legal">Who runs Afrivexis</Link></p></div>;
}
