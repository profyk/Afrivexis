import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import type { Row } from "@afrivexis/shared";
import { PageHead } from "@afrivexis/ui/ui";
import { site } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "About Afrivexis", alternates: { canonical: "/about" } };
/** The founder's photo, portrait, 4 by 5. A new one gets a new file name, because browsers keep the old file. Set to null to show the panel alone. */
const PHOTO: string | null = "/brand/founder.webp";
function Founder({ name, role, story }: { name?: string; role?: string; story?: string }) {
  if (!name || !story) return null;
  return <section className="mt-12" aria-labelledby="founder"><h2 id="founder">Our founder</h2>
    <div className="card mt-4 grid overflow-hidden !p-0 md:grid-cols-[17rem_1fr]">
      <div className="flex flex-col bg-navy text-white">{PHOTO && <img src={PHOTO} alt={name} width={640} height={800} loading="lazy" className="skip-low aspect-[4/5] w-full object-cover" />}<div className="flex grow flex-col justify-end px-6 pb-7 pt-8"><p className="font-head text-[1.6rem] font-semibold leading-tight">{name}</p>{role && <p className="mt-2 text-[#dbe4f5]">{role}</p>}</div><div aria-hidden="true" className="weave" /></div>
      <div className="space-y-4 px-6 py-7 md:px-8">{story.split(/\n\s*\n/).map((p, i) => <p key={i} className={i ? "" : "font-head text-[1.2rem] font-medium leading-snug text-head"}>{p}</p>)}</div>
    </div></section>;
}
export default async function About() {
  const { fields: f, pages } = await site();
  return <div className="wrap max-w-4xl py-8"><img src="/brand/logo.webp" alt="Afrivexis. Connecting Africa to Opportunity" width={640} height={373} className="skip-low mb-8 h-auto w-full max-w-sm rounded-[14px] dark:bg-white dark:p-5" /><PageHead title="About Afrivexis" /><p className="font-head max-w-3xl text-[1.3rem] font-medium leading-snug text-head">{f["about.mission"]}</p>
    <Founder name={f["founder.name"]} role={f["founder.role"]} story={f["founder.story"]} />
    <section className="mt-10"><h2>What we promise</h2><ul className="rows mt-2">{(f["about.promises"] ?? []).map((x: Row) => <li key={x.title} className="py-3.5"><strong className="block">{x.title}</strong>{x.text}</li>)}</ul></section>
    <section className="mt-10"><h2>What we do not do</h2><p className="mt-2 max-w-2xl">We do not take bids or applications for governments, hold money, or tell anyone where to invest. We show you the source, tell you what we checked, and help you find the right people.</p></section>
    <p className="mt-8 flex flex-wrap gap-5">{pages.map((p: Row) => <Link key={p.slug} className="link" href={`/p/${p.slug}`}>{p.title}</Link>)}<Link className="link" href="/offices">Our offices</Link><Link className="link" href="/partners">Partners</Link><Link className="link" href="/legal">Who runs Afrivexis</Link></p></div>;
}
