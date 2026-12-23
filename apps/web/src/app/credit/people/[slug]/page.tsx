import type { Metadata } from "next";
import { day } from "@afrivexis/shared";
import { need } from "@afrivexis/ui/lib/server";
import { land } from "@afrivexis/ui/minerals";
import { Share } from "@afrivexis/ui/report";
import { Badge, Note, PageHead } from "@afrivexis/ui/ui";
import { KIND } from "../../../../components/credit-words";

type P = { params: Promise<{ slug: string }> };
const load = async (p: P["params"]) => need(`/credit/people/${encodeURIComponent((await p).slug)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const h = await load(params); return { title: `${h.title}, ${h.name}`, description: h.story.slice(0, 150), alternates: { canonical: `/credit/people/${h.slug}` } }; }
export default async function Honour({ params }: P) {
  const h = await load(params);
  return <article className="wrap max-w-3xl py-8"><PageHead back={{ href: "/credit", label: "People we name" }} title={h.title} intro={<><strong className="text-ink">{h.name}</strong>, {land(h.country_code)}</>} />
    <div className="mb-5 flex flex-wrap gap-2"><Badge tone="gold">{KIND[h.kind]}</Badge><Badge>Named here since {day(h.shown_at)}</Badge></div>
    <p className="max-w-[42rem] whitespace-pre-line">{h.story}</p>
    <div className="mt-8"><Note title="What we checked">{h.checked} The rest is told by the person. Being named here is an honour, not a patent, a licence or a right to a mineral.</Note></div>
    <p className="mt-8 flex flex-wrap gap-5"><Share title={`${h.name}: ${h.title}`} /></p></article>;
}
