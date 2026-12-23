import { count, day, HARVEST, PRODUCE, QUALITY, UNIT, type Row } from "@afrivexis/shared";
import { Tile } from "./icon";
import Link from "./link";
import { price } from "./lists";
import { CompanyLevel, Papers } from "./transport";
import { Badge, Out } from "./ui";

/** Kinds that show only after a person confirmed the papers. */
export const CHECKED = ["livestock", "meat", "dairy", "processed"];
/** How much, in words: 400 bunches every week. */
export const amount = (f: Row) => `${count(f.quantity)} ${UNIT[f.unit]?.[Number(f.quantity) === 1 ? 0 : 1] ?? f.unit}${f.how_often === "once" ? "" : ` ${HARVEST[f.how_often as keyof typeof HARVEST].toLowerCase()}`}`;
export const ready = (f: Row) => new Date(f.available_from) <= new Date() ? `Ready now, until ${day(f.available_until)}` : `Ready from ${day(f.available_from)}`;
export const whereabouts = (f: Row) => [f.town, f.region].filter(Boolean).join(", ");
export function ProduceCard({ f }: { f: Row }) {
  return <li className="card card-link flex flex-col overflow-hidden !p-0">{f.picture ? <img src={f.picture.small} alt={f.picture.about} loading="lazy" decoding="async" className="skip-low aspect-[4/3] w-full bg-mist object-cover" /> : <span className="skip-low flex h-24 w-full items-center justify-center bg-mist"><Tile icon="leaf-outline" look="green" big /></span>}
    <div className="flex grow flex-col p-4"><p className="text-[.925rem] font-semibold text-bronze">{PRODUCE[f.kind as keyof typeof PRODUCE]}</p><h3 className="mt-0.5 text-[1.1rem]"><Link href={`/farmers/${f.id}`} className="cover hover:underline">{f.name}</Link></h3>
      <p className="mt-1 font-medium">{amount(f)}</p><p className="font-semibold">{price(f)}</p><p className="mt-1 text-soft">{f.company}, {whereabouts(f)}</p>
      <p className="mt-auto flex flex-wrap gap-2 pt-3"><Badge tone={new Date(f.available_from) <= new Date() ? "good" : "info"}>{ready(f)}</Badge>{f.quality && f.quality !== "unclassified" && <Badge>{QUALITY[f.quality as keyof typeof QUALITY]}</Badge>}{CHECKED.includes(f.kind) && <Badge tone="good">Papers confirmed</Badge>}<CompanyLevel level={f.verification_level} /></p></div></li>;
}
/** One rule with its official source and the day we read it. */
export const FarmRule = ({ r, id }: { r: Row; id?: string }) => <li id={id} className="scroll-mt-24 py-4"><h3 className="text-[1.05rem]">{r.title}</h3><p className="mt-1 max-w-[42rem]">{r.body}</p><p className="mt-1 text-[.95rem] text-soft"><Out href={r.source_url}>Read the official source</Out>. We read it on {day(r.checked_on)}.</p></li>;
export function CompanyFarm({ f }: { f: Row }) {
  return <section><h2 className="mb-3">From the farm</h2><ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{f.produce.map((x: Row) => <ProduceCard key={x.id} f={x} />)}</ul>
    {!!f.papers.length && <details className="mt-4"><summary className="inline-block py-1.5 font-semibold text-blue">Farm papers we confirmed ({f.papers.length})</summary><Papers list={f.papers} /></details>}</section>;
}
