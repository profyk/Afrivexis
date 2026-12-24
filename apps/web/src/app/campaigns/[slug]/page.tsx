import type { Metadata } from "next";
import { day } from "@afrivexis/shared";
import { CampaignParts } from "@/components/campaign-parts";
import { Badge, Out, PageHead } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
type P = { params: Promise<{ slug: string }> };
const load = async (p: P["params"]) => need(`/campaigns/${encodeURIComponent((await p).slug)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const c = await load(params); return { title: c.title, description: c.summary, alternates: { canonical: `/campaigns/${c.slug}` } }; }
export default async function Campaign({ params }: P) {
  const c = await load(params);
  return <article className="wrap max-w-4xl py-8"><PageHead back={{ href: "/campaigns", label: "All campaigns" }} title={c.title} intro={c.summary} /><div className="mb-6 flex flex-wrap gap-2"><Badge tone="gold" long>Sponsored by {c.sponsor}</Badge>{c.audience && <Badge>For: {c.audience}</Badge>}<Badge>Until {day(c.ends_on)}</Badge></div><CampaignParts c={c} />
    {c.offer_text && <aside className="mt-10 rounded-[10px] border-2 border-gold p-5"><Badge tone="gold">Advertisement</Badge><h2 className="mt-2">An offer from {c.sponsor}</h2><p className="mt-2 whitespace-pre-line">{c.offer_text}</p>{c.offer_url && <p className="mt-2"><Out href={c.offer_url}>See the offer</Out></p>}<p className="mt-3 text-soft">{c.licence_details}. This offer is not part of the lessons, and Afrivexis does not recommend it.</p></aside>}</article>;
}
