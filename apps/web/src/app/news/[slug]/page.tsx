import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { day, moment, plural, TOPIC } from "@afrivexis/shared";
import { Level } from "@afrivexis/ui/lists";
import { Prose } from "@afrivexis/ui/markdown";
import { Gallery } from "@afrivexis/ui/media";
import { Report, Share } from "@afrivexis/ui/report";
import { Labels } from "@afrivexis/ui/story";
import { Badge, Note, Out, PageHead } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
type P = { params: Promise<{ slug: string }> };
const load = async (p: P["params"]) => need(`/stories/${encodeURIComponent((await p).slug)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const s = await load(params), picture = s.media.find((m: { kind: string }) => m.kind === "picture"); return { title: s.title, description: s.summary, alternates: { canonical: `/news/${s.slug}` }, openGraph: picture ? { images: [picture.small] } : undefined }; }
export default async function Story({ params }: P) {
  const s = await load(params);
  return <article className="wrap max-w-4xl py-8"><PageHead back={{ href: `/news?kind=${s.kind}`, label: "Tutorials and news" }} title={s.title} intro={s.summary} />
    <div className="mb-6 flex flex-wrap items-center gap-2 text-soft"><Labels s={s} /><Badge>{TOPIC[s.topic as keyof typeof TOPIC]}</Badge><span>{[s.minutes && plural(s.minutes, "minute"), day(s.published_at)].filter(Boolean).join(", ")}</span></div>
    {s.caution && <div className="mb-6"><Note tone="bad" title="Be careful with this merchant">{s.caution}</Note></div>}
    <div className="mb-8"><Gallery media={s.media} /></div><Prose>{s.body}</Prose>
    {s.source_url && <p className="mt-8">Where this news comes from: <Out href={s.source_url}>{new URL(s.source_url).hostname}</Out></p>}
    <aside className="box mt-10"><h2 className="text-[1rem]">By</h2><p className="mt-1 font-semibold">{s.merchant_page ? <Link className="link" href={`/companies/${s.merchant_page}`}>{s.merchant}</Link> : s.merchant}</p><p className="mt-2">{s.institution_status === "pending" ? <Badge tone="warn">Institution not confirmed</Badge> : <Level level={s.verification_level} />}</p><p className="mt-3 text-soft">These are the merchant’s own words. We looked at them before they were published. Afrivexis does not give legal, tax or investment advice.</p></aside>
    <div className="mt-8 flex flex-wrap gap-5 border-t border-line pt-5"><Share title={s.title} /><Report type="story" id={s.id} label="Something is wrong here" /><span className="text-soft">Updated {moment(s.updated_at)}</span></div></article>;
}
