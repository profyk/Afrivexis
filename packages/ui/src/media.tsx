"use client";
import { useId, useRef, useState } from "react";
import { MEDIA_STAGE, mediaForm, plural, stageField, type Field, type Row } from "@afrivexis/shared";
import { FormButton } from "./area";
import { Act, useApp, useLoad, View } from "./client";
import { Icon } from "./icon";
import Link from "./link";
import { Report } from "./report";
import { Badge } from "./ui";

const size = (bytes: number) => bytes < 1e6 ? `${Math.max(1, Math.round(bytes / 1000))} KB` : `${(bytes / 1e6).toFixed(1)} MB`;
const length = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
const FROM: Record<string, string> = { youtube: "YouTube", vimeo: "Vimeo", mux: "Afrivexis" };
/** The player's address. Players stay in the version that keeps the least about the viewer. */
function player(m: Row, low: boolean) {
  if (m.provider === "youtube") return `https://www.youtube-nocookie.com/embed/${m.video_id}?autoplay=1&rel=0`;
  if (m.provider === "vimeo") return `https://player.vimeo.com/video/${m.video_id}${m.video_id.includes("?") ? "&" : "?"}autoplay=1&dnt=1`;
  return `https://player.mux.com/${m.video_id}?autoplay&title=0&disable-cookies&disable-mux-data&accent-color=%23c98a1b${low ? "&max-resolution=360p" : ""}`;
}
/** Nothing loads from the video's site before someone presses play. */
export function Video({ m }: { m: Row }) {
  const { api, low } = useApp(), [on, set] = useState(false);
  if (!m.video_id) return null;
  const play = () => { set(true); if (m.status) return; try { sessionStorage.setItem("video", m.id); } catch { /* the browser keeps nothing */ } api(`/media/${m.id}/played`, { method: "POST" }).catch(() => {}); }; // staff and merchants see a status, and their own look does not count
  return <figure>{on ? <iframe className="aspect-video w-full rounded-[10px] bg-navy" src={player(m, low)} title={m.about} allow="autoplay; fullscreen; picture-in-picture; encrypted-media" allowFullScreen referrerPolicy="strict-origin-when-cross-origin" />
    : <button type="button" onClick={play} className="on-navy flex aspect-video w-full flex-col items-center justify-center gap-1 rounded-[10px] bg-navy p-4 text-center text-white"><Icon name="play-circle-outline" className="size-12 text-gold" /><span className="font-semibold">Play video<span className="sr-only">: {m.about}</span></span><span className="text-[.925rem] text-[#d5def0]">{[m.seconds && length(m.seconds), m.provider !== "mux" && `Plays from ${FROM[m.provider]}`, low && "Uses more data"].filter(Boolean).join(". ")}</span></button>}
    <figcaption className="mt-1.5 flex flex-wrap justify-between gap-x-4 text-[.95rem] text-soft"><span>{m.about}</span>{!m.status && <Report type="media" id={m.id} label="Report this video" />}</figcaption></figure>;
}
/** Pictures and videos on a public page. With low data on, pictures wait until someone asks for them. */
export function Gallery({ media, small }: { media?: Row[]; small?: boolean }) {
  const { low } = useApp(), [show, set] = useState(false), pictures = media?.filter((m) => m.kind === "picture") ?? [], videos = media?.filter((m) => m.kind === "video") ?? [];
  if (!pictures.length && !videos.length) return null;
  return <div className="space-y-4">{!!pictures.length && (low && !show ? <button type="button" className="btn btn-line btn-small" onClick={() => set(true)}>Show {plural(pictures.length, "picture")} ({size(pictures.reduce((n, p) => n + p.small_bytes, 0))})</button>
    : <ul className={`grid gap-3 ${small ? "grid-cols-3 sm:grid-cols-4" : pictures.length === 1 ? "max-w-2xl" : "grid-cols-2 md:grid-cols-3"}`}>{pictures.map((p) => <li key={p.id}><a href={p.url} target="_blank" rel="noopener noreferrer" className="block"><img src={pictures.length === 1 && !small && !low ? p.url : p.small} alt={p.about} width={p.width} height={p.height} loading="lazy" decoding="async" className={`w-full rounded-[10px] bg-mist ${pictures.length === 1 && !small ? "h-auto" : "aspect-[4/3] object-cover"}`} /><span className="sr-only"> (opens the full picture in a new tab)</span></a></li>)}</ul>)}
    {!!videos.length && <ul className={`grid gap-4 ${videos.length === 1 ? "max-w-2xl" : "sm:grid-cols-2"}`}>{videos.map((v) => <li key={v.id}><Video m={v} /></li>)}</ul>}</div>;
}

const PART = 8 * 1024 * 1024; // Mux takes parts that are a multiple of 256 KB
function put(url: string, file: File, from: number, moved: (n: number) => void) {
  return new Promise<void>((done, fail) => {
    const to = Math.min(from + PART, file.size), x = new XMLHttpRequest();
    x.open("PUT", url); x.setRequestHeader("Content-Range", `bytes ${from}-${to - 1}/${file.size}`);
    x.upload.onprogress = (e) => moved(from + e.loaded);
    x.onload = () => [200, 201, 308].includes(x.status) ? done() : fail(new Error(String(x.status)));
    x.onerror = () => fail(new Error("offline"));
    x.send(file.slice(from, to));
  });
}
const online = () => navigator.onLine ? Promise.resolve() : new Promise<void>((go) => addEventListener("online", () => go(), { once: true }));
type Sending = { id: string; url: string; file: File; from: number };
/** Sends a video in parts. A part that fails on a weak connection is sent again, not the whole file. Without a connection it waits. After six failures it stops, and `job.from` says where to go on. */
async function sendVideo(job: Sending, moved: (n: number) => void) {
  const { url, file } = job;
  const stay = (e: BeforeUnloadEvent) => e.preventDefault(); addEventListener("beforeunload", stay);
  try {
    for (; job.from < file.size; job.from += PART) for (let tries = 1; ; tries++) {
      try { await put(url, file, job.from, moved); break; } catch { if (tries === 6) throw new Error("The connection dropped. Press Save to go on from where it stopped."); await new Promise((r) => setTimeout(r, 1000 * 2 ** tries)); await online(); }
    }
  } finally { removeEventListener("beforeunload", stay); }
}
/** How long a video on this device is, or 0 when the browser cannot read it. */
const lasts = (file: File) => new Promise<number>((done) => { const v = document.createElement("video"), url = URL.createObjectURL(file), end = (n: number) => { clearTimeout(late); URL.revokeObjectURL(url); done(n); }, late = setTimeout(() => end(0), 4000); v.preload = "metadata"; v.onloadedmetadata = () => end(Number.isFinite(v.duration) ? v.duration : 0); v.onerror = () => end(0); v.src = url; });

function Pick({ accept, label, help, file, set }: { accept: string; label: string; help: string; file: File | null; set: (f: File | null) => void }) {
  const id = useId();
  return <div className="space-y-1.5"><label htmlFor={id} className="block font-semibold">{label}</label><p id={`${id}h`} className="text-[.925rem] text-soft">{help}</p><input id={id} type="file" accept={accept} aria-describedby={`${id}h`} className="field" onChange={(e) => set(e.target.files?.[0] ?? null)} />{file && <p className="text-[.925rem]">{size(file.size)}</p>}</div>;
}
/** Pictures of a job or a site, in the order the work went. */
export function Stages({ media }: { media: Row[] }) {
  const groups = [...Object.entries(MEDIA_STAGE), ["", "Other pictures"]].map(([k, l]) => [l, media.filter((m) => (m.stage ?? "") === k)] as const).filter(([, g]) => g.length);
  return <div className="space-y-6">{groups.map(([l, g]) => <div key={l}>{(groups.length > 1 || l !== "Other pictures") && <h3 className="mb-2">{l}</h3>}<Gallery media={g} /></div>)}</div>;
}
const POOR: Record<string, string> = { blank: "It is almost one plain colour.", dark: "It looks very dark.", blurred: "It looks blurred." };
const STATE: Record<string, ["info" | "good" | "warn" | "bad", string]> = { broken: ["bad", "Does not play"], processing: ["info", "Being prepared"], waiting: ["warn", "Waiting for our check"], shown: ["good", "Public"] };
/** Where a merchant adds and removes pictures and videos: on the merchant page, a product, an opportunity or a story. */
export function MediaBox({ org, place, id, title = "Pictures and videos", intro, locked, onChange }: { org: string; place: "company" | "offering" | "opportunity" | "story" | "project" | "showcase" | "produce"; id?: string; title?: string; intro?: string; locked?: boolean; onChange?: () => void }) {
  const { api, meta, say } = useApp(), base = `/organisations/${org}/media`, l = useLoad(meta.features.media ? `${base}?place=${place}${id ? `&target=${id}` : ""}` : null), file = useRef<File | null>(null), job = useRef<Sending | null>(null), [picked, setPicked] = useState<File | null>(null), [sent, setSent] = useState<number | null>(null);
  if (!meta.features.media) return null;
  const stages = place === "project" || place === "showcase", form = stages ? [stageField, ...mediaForm] : mediaForm, told = place === "project" ? "Added." : "Added. Our team looks at it before it is public.", where = { place, ...(id ? { target: id } : {}) }, choose = (f: File | null) => { file.current = f; setPicked(f); }, fresh = () => { choose(null); setSent(null); l.reload(); onChange?.(); }, videos = meta.videos ?? {}, link: Field = { name: "url", label: "Link to one YouTube or Vimeo video", kind: "url", required: true, help: "Put the video on your own channel first, then paste its link here. Watching is free for everyone." };
  const need = () => { if (!file.current) throw new Error("Choose a file first."); return file.current; };
  const picture = async (v: Row) => { const d = new FormData(); d.append("file", need()); for (const [k, x] of Object.entries({ ...v, ...where })) d.append(k, String(x)); const { poor } = await api<{ poor: string[] }>(`${base}/picture`, { method: "POST", body: d }); say(poor.length ? `Added, but look again. ${poor.map((p) => POOR[p]).join(" ")} A clearer picture is more likely to be approved.` : told); fresh(); };
  const video = async (v: Row) => {
    const f = need(), most = videos.max_minutes; if (await lasts(f) > most * 60) throw new Error(`Videos can be up to ${most} minutes long.`);
    if (job.current && job.current.file !== f) { await api(`${base}/${job.current.id}`, { method: "DELETE" }).catch(() => {}); job.current = null; }
    if (!job.current) { const up = await api(`${base}/upload`, { method: "POST", body: { ...v, ...where } }); job.current = { ...up, file: f, from: 0 } as Sending; setSent(0); }
    await sendVideo(job.current, (n) => setSent(n / f.size)); job.current = null;
    say("Sent. We tell you when it is ready to play."); fresh();
  };
  const room = l.data?.uploads ?? { allowed: 0, used: 0 };
  const links = l.data?.links ?? { allowed: null, used: 0 }, full = links.allowed !== null && links.used >= links.allowed;
  const Add = <div className="flex flex-wrap gap-2">
    {meta.pictures && <FormButton label="Add a picture" fields={form} send={picture}>{() => <Pick accept="image/jpeg,image/png,image/webp" label="Picture" help="JPG, PNG or WebP, up to 10 MB. We remove hidden details, such as where it was taken." file={picked} set={choose} />}</FormButton>}
    {videos.enabled && room.used < room.allowed && <FormButton label="Upload a video" fields={form} send={video}>{() => <><Pick accept="video/*" label="Video" help={`Up to ${videos.max_minutes} minutes, in up to full HD. Keep this page open while it is sent. It waits when the connection drops.`} file={picked} set={choose} />{sent !== null && <div role="status"><progress className="h-2.5 w-full accent-tick" max={1} value={sent} aria-label="Video sent" /><p>{Math.round(sent * 100)}% sent</p></div>}</>}</FormButton>}
    {!full && <FormButton label="Add a video link" fields={[link, ...form]} send={async (v) => { await api(`${base}/video`, { method: "POST", body: { ...v, ...where } }); say(told); fresh(); }} />}</div>;
  return <section className="mb-12"><div className="mb-3 flex flex-wrap items-center justify-between gap-3"><div className="max-w-xl"><h2>{title}</h2><p className="text-soft">{intro ?? "Our team looks at each one before it is public."}{!meta.pictures && " Picture upload opens soon."}</p>{!locked && videos.enabled && l.data && <p className="mt-1">{room.allowed ? `${room.used} of ${room.allowed} uploaded videos used.` : <>Upload your own videos in full HD with a paid plan. You can also add YouTube and Vimeo links. <Link className="link" href="/pricing">See the plans</Link></>}</p>}{!locked && links.allowed !== null && <p className="mt-1">{links.used} of {plural(links.allowed, "video link")} used. {full && <Link className="link" href="/pricing">See the plans for more</Link>}</p>}</div>{!locked && Add}</div>
    <View from={l} rows={1}>{(d) => d.items.length ? <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3">{d.items.map((m: Row) => <li key={m.id} className="min-w-0">{m.kind === "picture" ? <a href={m.url} target="_blank" rel="noopener noreferrer"><img src={m.small} alt={m.about} width={m.width} height={m.height} loading="lazy" className="aspect-[4/3] w-full rounded-[10px] bg-mist object-cover" /></a> : <div className="on-navy flex aspect-[4/3] w-full flex-col items-center justify-center gap-1 rounded-[10px] bg-navy text-center text-white"><Icon name="play-circle-outline" className="size-9 text-gold" /><span className="text-[.925rem]">{[m.provider === "mux" ? "Uploaded" : FROM[m.provider], m.seconds && length(m.seconds)].filter(Boolean).join(", ")}</span></div>}
      <p className="mt-1.5 text-[.95rem]">{m.about}</p>{m.kind === "video" && m.status === "shown" && <p className="text-[.925rem] text-soft">{plural(m.plays, "view")}, {m.enquiries === 1 ? "1 enquiry" : `${m.enquiries} enquiries`}</p>}{m.broken && <p className="text-[.925rem] text-bad">{m.broken}</p>}<div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">{stages && m.stage && <Badge>{MEDIA_STAGE[m.stage as keyof typeof MEDIA_STAGE]}</Badge>}{(place !== "project" || m.status !== "waiting") && <Badge tone={STATE[m.status][0]}>{STATE[m.status][1]}</Badge>}{m.status === "broken" && !locked && <Act className="link" done="It plays again. Our team looks at it once more." run={async () => { await api(`${base}/${m.id}/again`, { method: "POST" }); fresh(); }}>Check again<span className="sr-only">: {m.about}</span></Act>}{!locked && !(place === "showcase" && m.on_job) && <Act className="link text-bad" confirm={{ title: `Remove this ${m.kind}?`, text: "You cannot undo this.", yes: "Remove" }} done="Removed." run={async () => { await api(`${base}/${m.id}`, { method: "DELETE" }); fresh(); }}>Remove<span className="sr-only">: {m.about}</span></Act>}</div></li>)}</ul> : <p className="rounded-[10px] bg-mist px-4 py-4 text-soft">Nothing here yet.</p>}</View></section>;
}
/** The same box in a window, for one product or one post in a list. */
export function MediaButton(p: { org: string; place: "offering" | "opportunity" | "produce"; id: string; name: string }) {
  const { meta } = useApp(), [open, set] = useState(false);
  return meta.features.media ? <><button type="button" className="btn btn-line btn-small" aria-expanded={open} onClick={() => set(!open)}>{open ? "Close pictures" : "Pictures"}<span className="sr-only"> for {p.name}</span></button>{open && <div className="basis-full"><MediaBox org={p.org} place={p.place} id={p.id} title={`Pictures and videos: ${p.name}`} /></div>}</> : null;
}
