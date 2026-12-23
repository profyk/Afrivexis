import { day, JOB, plural, WORK_KIND, WORK_STAGE, type Row } from "@afrivexis/shared";
import { Icon } from "./icon";
import Link from "./link";
import { Badge } from "./ui";

export const JobStatus = ({ value }: { value: string }) => <Badge tone={JOB[value]?.tone}>{JOB[value]?.label ?? value}</Badge>;
/** A site or finished work in a list. Only work that was followed here and confirmed carries the badge. */
export function WorkCard({ w }: { w: Row }) {
  return <li className="card card-link flex flex-col gap-3 overflow-hidden">{w.picture && <img src={w.picture} alt="" loading="lazy" decoding="async" className="skip-low -mx-[1.1rem] -mt-[1.1rem] aspect-[4/3] w-[calc(100%+2.2rem)] max-w-none bg-mist object-cover" />}
    <div className="flex flex-wrap items-center gap-2"><Badge tone="info">{WORK_KIND[w.kind as keyof typeof WORK_KIND]}</Badge>{w.confirmed ? <Badge tone="good">Finish confirmed</Badge> : <Badge>{WORK_STAGE[w.stage as keyof typeof WORK_STAGE]}</Badge>}</div>
    <h3 className="text-[1.1rem]"><Link href={`/work/${w.slug}`} className="cover hover:underline">{w.title}</Link></h3>
    <p className="mt-auto text-[.925rem] text-soft">{[w.merchant, w.place, w.finished_on && `Finished ${day(w.finished_on)}`].filter(Boolean).join(" · ")}</p></li>;
}
/** The track record in one line, for lists and tables. */
export const recordLine = (r?: Row | null) => !r ? "" : r.on_hold ? "Cannot take new work now" : [r.finished ? `${plural(r.finished, "job")} finished, ${r.on_time} on time` : "No finished jobs here yet", r.unfinished && `${r.unfinished} not finished`].filter(Boolean).join(", ");
/** Jobs followed on Afrivexis, counted. It says so when there is nothing to count yet, because that is not a bad sign. */
export function TrackRecord({ r }: { r: Row }) {
  const rows: [number, string, "good" | "warn"][] = [[r.finished, "finished and confirmed", "good"], [r.on_time, "finished on time", "good"], [r.running, "running now", "good"], [r.unfinished, "not finished", "warn"], [r.turned_down, "turned down after winning", "warn"]];
  return <div>{r.on_hold && <p className="mb-3 rounded-[10px] bg-badbg px-4 py-3 font-semibold text-bad">This business cannot take new work right now, under our job rules.</p>}
    {r.finished || r.unfinished || r.running || r.turned_down ? <ul className="flex flex-wrap gap-x-8 gap-y-3">{rows.filter(([n], i) => n || i < 2).map(([n, l, tone]) => <li key={l} className="flex items-center gap-2"><Icon name={tone === "good" ? "checkmark-circle-outline" : "alert-circle-outline"} className={`size-6 ${tone === "good" ? "text-good" : "text-warn"}`} /><span><strong className="tabular-nums">{n}</strong> {l}</span></li>)}</ul> : <p>No jobs followed on Afrivexis yet. A new business starts here too.</p>}
    {!!r.finished && <p className="mt-2 text-soft">{r.checked === r.finished ? "Each one was confirmed by our team or by a client we checked." : r.checked ? `${r.checked} of them confirmed by our team or by a client we checked. The others by clients we have not checked.` : "Confirmed by clients we have not checked."}</p>}
    {!!(r.given || r.let_down) && <p className="mt-2 text-soft">As a client: {plural(r.given, "job")} given and confirmed{r.let_down ? `, ${r.let_down} ended because of them` : ""}{r.paid_answers ? `. They say they paid on time for ${r.paid_on_time} of ${r.paid_answers}` : ""}.</p>}</div>;
}
