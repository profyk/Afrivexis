"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { day, MEDIA_STAGE, showcaseForm, WORK_KIND, WORK_STAGE, type Row } from "@afrivexis/shared";
import Link from "@afrivexis/ui/link";
import { Head } from "@afrivexis/ui/area";
import { Act, useApp, useLoad, View } from "@afrivexis/ui/client";
import { Form } from "@afrivexis/ui/form";
import { MediaBox } from "@afrivexis/ui/media";
import { Empty, Note, Status } from "@afrivexis/ui/ui";
import type { OrgProps } from "./org";

/** Industrial sites, road construction and finished work, shown in public after our team has looked. */
export function Showcases({ org, path }: OrgProps) {
  const l = useLoad<Row[]>(path[0] ? null : `/organisations/${org}/showcases`), base = `/orgs/${org}/showcases`;
  if (path[0] === "new") return <New org={org} base={base} />;
  if (path[0]) return <One key={path[0]} id={path[0]} org={org} back={base} />;
  return <><Head title="Sites and finished work" intro="Show your factory or site, roads and buildings under construction, and the work you completed."><Link className="btn btn-main" href={`${base}/new`}>Add a site or work</Link></Head><View from={l}>{(d) => d.length ? <ul className="rows">{d.map((s) => <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-4"><div className="min-w-0 flex-1 basis-60"><Link className="font-semibold hover:underline" href={`${base}/${s.id}`}>{s.title}</Link><p className="text-soft">{WORK_KIND[s.kind as keyof typeof WORK_KIND]}, {WORK_STAGE[s.stage as keyof typeof WORK_STAGE].toLowerCase()}, changed {day(s.updated_at)}</p></div><Status value={s.status} /></li>)}</ul> : <Empty title="Nothing here yet"><p>Buyers trust what they can see. Start with one site or one finished job.</p></Empty>}</View></>;
}
function New({ org, base }: { org: string; base: string }) {
  const { api } = useApp(), router = useRouter(), job = useSearchParams().get("job"), l = useLoad(job ? `/projects/${job}` : null), p = l.data;
  if (job && !p) return <View from={l}>{() => null}</View>;
  const start = p ? { title: p.title, stage: "completed", kind: p.kind === "goods" ? "delivery" : undefined, summary: p.proof_note, country_code: p.country_code, place: p.place, started_on: p.started_at?.slice(0, 10), finished_on: p.finished_at?.slice(0, 10), ...(p.client_may_be_named ? { client_name: p.client_name, client_agreed: true } : {}) } : { country_code: "ZA" };
  return <><Head title={p ? "Show this work in public" : "Add a site or work"} intro={p ? "The page will say that the finish was confirmed. Leave out anything private. You choose the pictures next." : "Save it first. You then add pictures and send it to our team."}><Link className="btn btn-line" href={base}>Back</Link></Head><Form fields={showcaseForm(!!p)} start={start} submit="Save and go on" send={async (v) => { const s = await api(`/organisations/${org}/showcases`, { method: "POST", body: { ...v, ...(p ? { project_id: p.id } : {}) } }); router.push(`${base}/${s.id}`); }} /></>;
}
function One({ id, org, back }: { id: string; org: string; back: string }) {
  const { api, say } = useApp(), router = useRouter(), url = `/my-showcases/${id}`, l = useLoad(url), [edit, setEdit] = useState(false), [n, again] = useState(0), move = (status: string) => async () => { await api(`${url}/status`, { method: "POST", body: { status } }); l.reload(); };
  return <View from={l}>{(s) => <><Head title={s.title} intro={`${WORK_KIND[s.kind as keyof typeof WORK_KIND]}, ${WORK_STAGE[s.stage as keyof typeof WORK_STAGE].toLowerCase()}${s.place ? `, ${s.place}` : ""}`}><Link className="btn btn-line" href={back}>All</Link></Head>
    <div className="mb-6 flex flex-wrap items-center gap-2"><Status value={s.status} />{["draft", "refused"].includes(s.status) && <Act className="btn btn-main btn-small" done="Sent. We tell you when it is live." run={move("in_review")}>Send for review</Act>}{s.status === "in_review" && <Act className="btn btn-line btn-small" run={move("draft")}>Take it back</Act>}{s.status !== "in_review" && <button type="button" className="btn btn-line btn-small" onClick={() => setEdit(!edit)}>{edit ? "Stop editing" : "Edit the text"}</button>}{s.status === "live" && <><Link className="btn btn-line btn-small" href={`/work/${s.slug}`}>See it</Link><Act className="btn btn-line btn-small" confirm={{ title: "Hide this?", text: "To show it again, our team looks at it once more.", yes: "Hide it" }} run={move("hidden")}>Hide</Act></>}{s.status === "hidden" && <Act className="btn btn-line btn-small" run={move("draft")}>Use it again</Act>}
      <Act className="btn btn-bad btn-small" confirm={{ title: "Delete this?", text: s.project_id ? "Pictures that are proof on the job stay there. Others are deleted." : "Its pictures and videos go too. You cannot undo this.", yes: "Delete" }} done="Deleted." run={async () => { await api(url, { method: "DELETE" }); router.push(back); }}>Delete</Act></div>
    {s.review_note && s.status !== "live" && <div className="mb-6"><Note tone="warn" title="Our team wrote">{s.review_note}</Note></div>}{s.status === "in_review" && <div className="mb-6"><Note>Our team is looking at this. Take it back if you want to change something.</Note></div>}{s.project_id && <div className="mb-6"><Note tone="good" title="This work was confirmed on Afrivexis">The public page says so. The price and the messages stay private. <Link className="link" href={`/orgs/${org}/projects/${s.project_id}`}>Open the job</Link></Note></div>}
    {edit && s.status !== "in_review" ? <div className="mb-12">{s.status === "live" && <div className="mb-5"><Note tone="warn">After a change this is a draft again, until our team has looked.</Note></div>}<Form key={s.updated_at} fields={showcaseForm(!!s.project_id)} start={s} send={async (v) => { await api(url, { method: "PUT", body: { ...v, ...(s.project_id ? { project_id: s.project_id } : {}) } }); say("Saved."); setEdit(false); l.reload(); }} /></div> : <div className="mb-10 max-w-[42rem] whitespace-pre-line">{s.summary}</div>}
    {!!s.job_pictures.length && s.status !== "in_review" && <Choose s={s} save={async (ids) => { await api(`${url}/pictures`, { method: "PUT", body: { media_ids: ids } }); say("Saved."); l.reload(); again(n + 1); }} />}
    <MediaBox key={n} org={org} place="showcase" id={id} locked={s.status === "in_review"} intro="Check that no faces, number plates or papers can be read, unless the person agreed. The first picture of the finished work shows in lists." /></>}</View>;
}
/** Which private pictures from the job may also be public. */
function Choose({ s, save }: { s: Row; save: (ids: string[]) => Promise<void> }) {
  const [on, set] = useState<string[]>(() => s.job_pictures.filter((m: Row) => m.showcase_id === s.id).map((m: Row) => m.id));
  return <section className="mb-10"><h2>Choose pictures from the job</h2><p className="text-soft">They are private now. Only the ones you choose become public, after our team has looked.</p><ul className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-4">{s.job_pictures.map((m: Row) => <li key={m.id}><label className="block cursor-pointer"><span className={`block overflow-hidden rounded-[10px] ring-2 ${on.includes(m.id) ? "ring-tick" : "ring-line"}`}>{m.kind === "picture" ? <img src={m.small} alt="" loading="lazy" className="aspect-[4/3] w-full object-cover" /> : <span className="flex aspect-[4/3] items-center justify-center bg-mist">Video</span>}</span><span className="mt-2 flex items-start gap-2"><input type="checkbox" className="mt-1 size-5 shrink-0 accent-tick" checked={on.includes(m.id)} onChange={(e) => set(e.target.checked ? [...on, m.id] : on.filter((x) => x !== m.id))} /><span>{m.about}{m.stage && <span className="block text-soft">{MEDIA_STAGE[m.stage as keyof typeof MEDIA_STAGE]}</span>}</span></span></label></li>)}</ul><Act className="btn btn-main btn-small mt-4" run={() => save(on)}>Use these pictures</Act></section>;
}
