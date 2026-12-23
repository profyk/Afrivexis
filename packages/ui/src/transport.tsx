import { CARRIER_LOOK, CARRY_BY, count, day, HOW_OFTEN, LOAD, plural, travels, type Row } from "@afrivexis/shared";
import { Tile } from "./icon";
import Link from "./link";
import { Level, price } from "./lists";
import { Badge, Note, Out } from "./ui";

const nation = (code: string) => new Intl.DisplayNames(["en"], { type: "region" }).of(code) ?? code;
const place = (name: string, code: string, show: boolean) => show ? `${name}, ${nation(code)}` : name;
/** The route in words, or the place where the work is done. Countries are named only when a border is crossed. */
export const route = (t: Row) => !travels(t.mode) ? `${place(t.from_place, t.from_country, true)}${t.through.length ? `, and serves ${plural(t.through.length, "other country", "other countries")}` : ""}` : `${place(t.from_place, t.from_country, t.cross_border)} to ${place(t.to_place, t.to_country, t.cross_border)}${t.both_ways ? ", and back" : ""}`;
export const carries = (t: Row) => t.goods.map((g: string) => LOAD[g as keyof typeof LOAD] ?? g).join(", ");
export const CarrierIcon = ({ mode, big }: { mode: string; big?: boolean }) => <Tile {...(CARRIER_LOOK[mode] ?? CARRIER_LOOK.road)} big={big} />;
/** Two different checks stand side by side, so this one says that it is about the company. */
export const CompanyLevel = ({ level }: { level: number }) => level > 0 ? <Level level={level} /> : <Badge>Company not verified</Badge>;
export function TransportRow({ t }: { t: Row }) {
  return <li className="card card-link flex gap-4"><span className="max-sm:hidden"><CarrierIcon mode={t.mode} /></span><div className="min-w-0 grow"><div className="flex flex-wrap items-center gap-2 text-[.925rem]"><span className="font-semibold text-bronze">{CARRY_BY[t.mode as keyof typeof CARRY_BY]}</span><Badge tone="good">Papers confirmed</Badge>{t.dangerous_goods && <Badge tone="warn">Dangerous goods</Badge>}</div>
    <h3 className="mt-1.5 text-[1.1rem]"><Link href={`/transport/${t.id}`} className="cover hover:underline">{t.title}</Link></h3><p className="mt-0.5 font-medium">{route(t)}</p>
    <p className="mt-0.5 text-soft">{[travels(t.mode) && HOW_OFTEN[t.frequency as keyof typeof HOW_OFTEN], carries(t), t.max_load_tonnes && `up to ${count(t.max_load_tonnes)} tonnes`].filter(Boolean).join(" · ")}</p>
    <p className="mt-2 flex flex-wrap items-center gap-2"><span className="font-semibold">{price(t)}</span><span className="text-soft">{t.company}</span><CompanyLevel level={t.verification_level} /></p></div></li>;
}
/** The papers a person confirmed, each with the rule behind it. */
export function Papers({ list }: { list: Row[] }) {
  return <ul className="rows">{list.map((p) => <li key={p.code} className="py-4"><p className="flex flex-wrap items-center gap-2"><strong>{p.title}</strong>{p.applies ? <Badge tone="good">Confirmed until {day(p.confirmed_until)}</Badge> : <Badge>Does not apply to this company</Badge>}</p>{p.source && <p className="text-soft">Checked {day(p.checked_on)}: {p.source}</p>}{p.law && <p className="mt-1 max-w-[42rem]">{p.law} <Out href={p.source_url}>Read the official source</Out></p>}</li>)}</ul>;
}
export const NoSupport = () => <p className="mt-3 text-[.95rem] text-soft">Information, not legal advice. We name unions and agreements so that you know which rules hold. It does not mean that a union supports a company or Afrivexis.</p>;
export function CompanyTransport({ t }: { t: Row }) {
  return <section><h2 className="mb-3">Transport services</h2>{t.services.length ? <ul className="rows">{t.services.map((s: Row) => <TransportRow key={s.id} t={s} />)}</ul> : <Note tone="warn" title="Transport papers not confirmed">Ask this company for its licence or permit before you hand over goods or money. <Link className="link" href="/transport/rules">See which papers it needs</Link></Note>}
    {!!t.papers.length && <details className="mt-4"><summary className="inline-block py-1.5 font-semibold text-blue">Papers we confirmed ({t.papers.length})</summary><Papers list={t.papers} /><NoSupport /></details>}</section>;
}
