"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { day, STORY, storyForm, type Row } from "@afrivexis/shared";
import Link from "@afrivexis/ui/link";
import { Head } from "@afrivexis/ui/area";
import { Act, useApp, useLoad, View } from "@afrivexis/ui/client";
import { Form } from "@afrivexis/ui/form";
import { MediaBox } from "@afrivexis/ui/media";
import type { OrgProps } from "./org";
import { Labels } from "@afrivexis/ui/story";
import { Empty, Note, Status } from "@afrivexis/ui/ui";

const ready = (v: Row) => ({ ...v, body: v.body ?? "" });
/** Tutorials, news and updates a merchant writes. Our team reads each one before the public does. */
export function Stories({ org, path }: OrgProps) {
  const { api } = useApp(), router = useRouter(), kind = useSearchParams().get("kind") ?? "tutorial", base = `/orgs/${org}/stories`, l = useLoad<Row[]>(path[0] ? null : `/organisations/${org}/stories`);
  if (path[0] === "new") return <><Head title="Write a tutorial, news or an update" intro="Save it first. You can then add pictures and videos, and send it to our team."><Link className="btn btn-line" href={base}>Back</Link></Head><Form key={kind} fields={storyForm} start={{ kind: kind in STORY ? kind : "tutorial", topic: "business" }} submit="Save and go on" send={async (v) => { const s = await api(`/organisations/${org}/stories`, { method: "POST", body: ready(v) }); router.push(`${base}/${s.id}`); }} /></>;
  if (path[0]) return <One key={path[0]} id={path[0]} org={org} back={base} />;
  return <><Head title="Tutorials and news" intro="Teach what you know, share news from your trade, or tell people what is new."><Link className="btn btn-main" href={`${base}/new`}>Write something</Link></Head><View from={l}>{(d) => d.length ? <ul className="rows">{d.map((s) => <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-4"><div className="min-w-0 flex-1 basis-60"><Link className="font-semibold hover:underline" href={`${base}/${s.id}`}>{s.title}</Link><p className="text-soft">{STORY[s.kind as keyof typeof STORY]}, changed {day(s.updated_at)}</p></div><Status value={s.status} /></li>)}</ul> : <Empty title="Nothing written yet"><p>A short tutorial is a good way to be found.</p></Empty>}</View></>;
}
function One({ id, org, back }: { id: string; org: string; back: string }) {
  const { api, say } = useApp(), router = useRouter(), url = `/my-stories/${id}`, l = useLoad(url), [edit, setEdit] = useState(false), move = (status: string) => async () => { await api(`${url}/status`, { method: "POST", body: { status } }); l.reload(); };
  return <View from={l}>{(s) => <><Head title={s.title} intro={s.summary}><Link className="btn btn-line" href={back}>All</Link></Head>
    <div className="mb-6 flex flex-wrap items-center gap-2"><Status value={s.status} /><Labels s={s} />{["draft", "refused"].includes(s.status) && <Act className="btn btn-main btn-small" done="Sent. We tell you when it is live." run={move("in_review")}>Send for review</Act>}{s.status === "in_review" && <Act className="btn btn-line btn-small" run={move("draft")}>Take it back</Act>}{s.status !== "in_review" && <button type="button" className="btn btn-line btn-small" onClick={() => setEdit(!edit)}>{edit ? "Stop editing" : "Edit the text"}</button>}{s.status === "live" && <><Link className="btn btn-line btn-small" href={`/news/${s.slug}`}>See it</Link><Act className="btn btn-line btn-small" confirm={{ title: "Hide this?", text: "To show it again, our team looks at it once more.", yes: "Hide it" }} run={move("hidden")}>Hide</Act></>}{s.status === "hidden" && <Act className="btn btn-line btn-small" run={move("draft")}>Use it again</Act>}
      <Act className="btn btn-bad btn-small" confirm={{ title: "Delete this?", text: "Its pictures and videos go too. You cannot undo this.", yes: "Delete" }} done="Deleted." run={async () => { await api(url, { method: "DELETE" }); router.push(back); }}>Delete</Act></div>
    {s.review_note && s.status !== "live" && <div className="mb-6"><Note tone="warn" title="Our team wrote">{s.review_note}</Note></div>}{s.status === "in_review" && <div className="mb-6"><Note>Our team is reading this. Take it back if you want to change something.</Note></div>}
    {edit && s.status !== "in_review" ? <div className="mb-12">{s.status === "live" && <div className="mb-5"><Note tone="warn">After a change this is a draft again, until our team has read it.</Note></div>}<Form key={s.updated_at} fields={storyForm} start={s} send={async (v) => { await api(url, { method: "PUT", body: ready(v) }); say("Saved."); setEdit(false); l.reload(); }} /></div> : s.body ? <div className="mb-10 max-w-[42rem] whitespace-pre-line">{s.body}</div> : <p className="mb-10 text-soft">No text yet.</p>}
    <MediaBox org={org} place="story" id={id} locked={s.status === "in_review"} intro="The first picture shows in lists. Pictures and videos go live together with the text." /></>}</View>;
}
