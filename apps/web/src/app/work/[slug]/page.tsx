import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { day, moment, WORK_KIND, WORK_STAGE } from "@afrivexis/shared";
import { Level } from "@afrivexis/ui/lists";
import { Stages } from "@afrivexis/ui/media";
import { Report, Share } from "@afrivexis/ui/report";
import { Badge, Facts, Note, PageHead } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
type P = { params: Promise<{ slug: string }> };
const load = async (p: P["params"]) => need(`/showcases/${encodeURIComponent((await p).slug)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const s = await load(params), picture = s.media.find((m: { kind: string }) => m.kind === "picture"); return { title: s.title, description: s.summary.slice(0, 160), alternates: { canonical: `/work/${s.slug}` }, openGraph: picture ? { images: [picture.small] } : undefined }; }
export default async function OneWork({ params }: P) {
  const s = await load(params), place = [s.place, new Intl.DisplayNames(["en"], { type: "region" }).of(s.country_code)].filter(Boolean).join(", ");
  return <article className="wrap py-8"><PageHead back={{ href: "/work", label: "Sites and finished work" }} title={s.title} intro={place} />
    <div className="mb-6 flex flex-wrap items-center gap-2"><Badge tone="info">{WORK_KIND[s.kind as keyof typeof WORK_KIND]}</Badge><Badge>{WORK_STAGE[s.stage as keyof typeof WORK_STAGE]}</Badge></div>
    {s.caution && <div className="mb-6"><Note tone="bad" title="Be careful with this business">{s.caution}</Note></div>}
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]"><div className="min-w-0 space-y-8"><p className="max-w-[42rem] whitespace-pre-line">{s.summary}</p><Stages media={s.media} /></div>
      <aside className="space-y-5">{s.confirmed ? <Note tone="good" title="Finish confirmed">{s.confirmed.by === "client" ? "The client confirmed on Afrivexis that this work was finished" : "Our team checked the proof of the finished work"}{s.confirmed.on_time ? ", on time" : ""}, on {day(s.confirmed.on)}.</Note> : <Note>{s.stage === "completed" ? "This job was not followed on Afrivexis. The merchant says it is finished." : "These are the merchant’s own words and pictures."}</Note>}
        <Facts items={[["Started", s.started_on && day(s.started_on)], ["Finished", s.finished_on && day(s.finished_on)], ["Client", s.client_name]]} />
        <div className="box"><h2 className="text-[1rem]">By</h2><p className="mt-1 font-semibold">{s.merchant_page ? <Link className="link" href={`/companies/${s.merchant_page}`}>{s.merchant}</Link> : s.merchant}</p><p className="mt-2">{s.institution_status === "pending" ? <Badge tone="warn">Institution not confirmed</Badge> : <Level level={s.verification_level} />}</p></div></aside></div>
    <div className="mt-8 flex flex-wrap gap-5 border-t border-line pt-5"><Share title={s.title} /><Report type="showcase" id={s.id} label="Something is wrong here" /><span className="text-soft">Updated {moment(s.updated_at)}</span></div></article>;
}
