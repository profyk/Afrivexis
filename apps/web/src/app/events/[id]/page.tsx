import type { Metadata } from "next";
import { moment, words } from "@afrivexis/shared";
import { EventJoin } from "@/components/event-join";
import { Report } from "@/components/report";
import { Badge, Facts, PageHead } from "@/components/ui";
import { need } from "@/lib/server";
type P = { params: Promise<{ id: string }> };
const load = async (p: P["params"]) => need(`/events/${encodeURIComponent((await p).id)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const e = await load(params); return { title: e.title, description: e.description.slice(0, 150), alternates: { canonical: `/events/${e.id}` } }; }
export default async function Event({ params }: P) {
  const e = await load(params);
  return <article className="wrap py-8"><PageHead back={{ href: "/events", label: "Events" }} title={e.title} />{e.sponsor_name && <Badge tone="gold">Sponsored by {e.sponsor_name}</Badge>}<div className="mt-4 grid gap-8 lg:grid-cols-[1fr_20rem]"><p className="max-w-[42rem] whitespace-pre-line">{e.description}</p><aside className="space-y-5"><div className="box"><EventJoin e={e} /></div><Facts items={[["Starts", moment(e.starts_at, e.timezone)], ["Ends", moment(e.ends_at, e.timezone)], ["Kind", words(e.kind)], ["Host", e.host], ["Place", e.location ?? "Online"], ["Places", e.capacity]]} /><Report type="event" id={e.id} /></aside></div></article>;
}
