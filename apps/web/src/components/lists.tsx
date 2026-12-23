import Link from "@/components/link";
import { CATEGORY, categoryLook, COMPANY_TYPE, count, day, initials, INVESTOR, money, plural, TYPES, words, type Row } from "@afrivexis/shared";
import { Tile } from "./icon";
import { Badge, Closing, Status } from "./ui";

export const value = (o: Row) => o.value_min || o.value_max ? o.value_min && o.value_max && Number(o.value_min) !== Number(o.value_max) ? `${money(o.value_min, o.currency)} to ${money(o.value_max, o.currency)}` : `${o.value_max ? "Up to " : "From "}${money(o.value_max ?? o.value_min, o.currency)}` : null;
export function OppRow({ o, regions = [], children }: { o: Row; regions?: Row[]; children?: React.ReactNode }) {
  const place = [regions.find((r) => r.id === o.region_id)?.name ?? o.location, o.country_code !== "ZA" && o.country_code].filter(Boolean).join(", ");
  return <li className="card card-link flex gap-4"><span className="max-sm:hidden"><Tile {...categoryLook(o.category)} /></span><div className="min-w-0 grow"><div className="flex flex-wrap items-center gap-2 text-[.925rem]"><span className="font-semibold text-bronze">{TYPES[o.category]?.[o.type] ?? words(o.type)}</span>{o.official ? <Badge tone="good">Official publisher</Badge> : <Status value={o.status} />}{o.status !== "closed" && o.status !== "cancelled" && <Closing at={o.closes_at} />}</div>
    <h3 className="mt-1.5 text-[1.1rem]"><Link href={`/opportunities/${o.id}`} className="cover hover:underline">{o.title}</Link></h3>
    <p className="mt-0.5 text-soft">{[o.buyer_name, place, value(o)].filter(Boolean).join(" · ")}</p>
    {o.excerpt && <p className="skip-low mt-1 line-clamp-2 max-w-3xl">{o.excerpt}</p>}{children}</div></li>;
}
export const Level = ({ level }: { level: number }) => level > 0 ? <Badge tone="gold">Verified, level {level}</Badge> : <Badge>Not verified</Badge>;
export function CompanyRow({ c, regions = [], children }: { c: Row; regions?: Row[]; children?: React.ReactNode }) {
  return <li className="card card-link flex gap-4"><Tile text={initials(c.name)} look="gold" /><div className="min-w-0 grow"><div className="flex flex-wrap items-center gap-2"><h3 className="text-[1.1rem]"><Link href={`/companies/${c.slug}`} className="cover hover:underline">{c.name}</Link></h3><Level level={c.verification_level} />{c.institution_status === "pending" && <Badge tone="warn">Institution not confirmed</Badge>}</div>
    {c.tagline && <p className="mt-0.5">{c.tagline}</p>}<p className="mt-0.5 text-soft">{[[c.city, regions.find((r) => r.id === c.region_id)?.name].filter(Boolean).join(", "), ...(c.company_types ?? []).map((x: string) => COMPANY_TYPE[x as keyof typeof COMPANY_TYPE] ?? words(x))].filter(Boolean).join(" · ")}</p>{children}</div></li>;
}
export function InvestorRow({ i }: { i: Row }) {
  return <li className="card card-link flex gap-4"><Tile text={initials(i.name)} look="green" /><div className="min-w-0 grow"><div className="flex flex-wrap items-center gap-2"><h3 className="text-[1.1rem]"><Link href={`/investment/${i.slug}`} className="cover hover:underline">{i.name}</Link></h3><Badge tone="info">{INVESTOR[i.kind as keyof typeof INVESTOR]}</Badge>{i.checked_on && <Badge tone="good">Facts checked {day(i.checked_on)}</Badge>}</div><p className="mt-1 line-clamp-2 max-w-3xl">{i.about}</p>
    <p className="mt-0.5 text-soft">{[i.instruments?.map(words).join(", "), i.amount_max && `${money(i.amount_min, i.currency)} to ${money(i.amount_max, i.currency)}`, i.next_intake && `Next intake ${day(i.next_intake)}`].filter(Boolean).join(" · ")}</p></div></li>;
}
export const LessonRow = ({ l, n }: { l: Row; n?: number }) => <li><Link href={`/learn/${l.slug}`} className="flex gap-4 rounded-[8px] px-3 py-3.5 hover:bg-sky">{n && <span className="font-head w-6 shrink-0 text-right font-semibold text-bronze">{n}</span>}<span><span className="block font-semibold">{l.title}</span><span className="text-soft">{l.summary}{l.minutes ? ` ${plural(l.minutes, "minute")}.` : ""}</span></span></Link></li>;
export const Found = ({ n, what, more }: { n: number; what: [string, string]; more?: boolean }) => <p className="mb-4 font-semibold" role="status">{more && "More than "}{count(n)} {n === 1 ? what[0] : what[1]}</p>;
export { CATEGORY };
