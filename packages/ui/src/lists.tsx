import Link from "./link";
import { CATEGORY, CONDITION, categoryLook, COMPANY_TYPE, count, countryName, day, initials, INVESTOR, money, plural, TYPES, words, type Row } from "@afrivexis/shared";
import { Flag } from "./flag";
import { Tile } from "./icon";
import { Badge, Closing, Status } from "./ui";

export const value = (o: Row) => o.value_min || o.value_max ? o.value_min && o.value_max && Number(o.value_min) !== Number(o.value_max) ? `${money(o.value_min, o.currency)} to ${money(o.value_max, o.currency)}` : `${o.value_max ? "Up to " : "From "}${money(o.value_max ?? o.value_min, o.currency)}` : null;
export function OppRow({ o, regions = [], children }: { o: Row; regions?: Row[]; children?: React.ReactNode }) {
  const place = [regions.find((r) => r.id === o.region_id)?.name ?? o.location, countryName(o.country_code)].filter(Boolean).join(", ");
  return <li className="card card-link flex gap-4"><span className="max-sm:hidden"><Tile {...categoryLook(o.category)} /></span><div className="min-w-0 grow"><div className="flex flex-wrap items-center gap-2 text-[.925rem]"><span className="font-semibold text-bronze">{TYPES[o.category]?.[o.type] ?? words(o.type)}</span>{o.official ? <Badge tone="good">Official publisher</Badge> : <Status value={o.status} />}{o.status !== "closed" && o.status !== "cancelled" && <Closing at={o.closes_at} />}</div>
    <h3 className="mt-1.5 text-[1.1rem]"><Link href={`/opportunities/${o.id}`} className="cover hover:underline">{o.title}</Link></h3>
    <p className="mt-0.5 text-soft"><Flag code={o.country_code} className="mr-1.5 inline-block align-[-.2em]" />{[o.buyer_name, place, value(o)].filter(Boolean).join(" · ")}</p>
    {o.excerpt && o.excerpt.trim() !== o.title.trim() && <p className="skip-low mt-1 line-clamp-2 max-w-3xl">{o.excerpt}</p>}{children}</div></li>;
}
export const Level = ({ level }: { level: number }) => level > 0 ? <Badge tone="gold">Verified, level {level}</Badge> : <Badge>Not verified</Badge>;
/** Says plainly that a seller is outside Africa. It is a fact about the place, not a mark of quality. */
export const Abroad = ({ from }: { from: string }) => <Badge tone="info"><Flag code={from} className="!h-3 !w-4" />International seller, {countryName(from)}</Badge>;
export const price = (p: Row) => p.price_from ? `From ${money(p.price_from, p.currency)}${p.price_unit ? ` ${/^(each|per )/.test(p.price_unit) ? "" : "per "}${p.price_unit}` : ""}` : "Ask for a price";
export function ProductCard({ p }: { p: Row }) {
  return <li className="card card-link flex flex-col overflow-hidden !p-0">{p.picture ? <img src={p.picture.small} alt={p.picture.about} loading="lazy" decoding="async" className="skip-low aspect-[4/3] w-full bg-mist object-cover" /> : <span className="skip-low flex h-28 w-full items-center justify-center bg-mist"><Tile icon="pricetag-outline" look="gold" big /></span>}
    <div className="flex grow flex-col p-4"><h3 className="text-[1.1rem]"><Link href={`/products/${p.id}`} className="cover hover:underline">{p.name}</Link></h3><p className="mt-1 font-semibold">{price(p)}</p><p className="mt-1 text-soft">{!p.international && <Flag code={p.country_code} className="mr-1.5 inline-block align-[-.2em]" />}{p.company}{p.international ? "" : `, ${[p.city, countryName(p.country_code)].filter(Boolean).join(", ")}`}</p>
      <p className="mt-auto flex flex-wrap gap-2 pt-3">{p.international && <Abroad from={p.country_code} />}<Level level={p.verification_level} />{p.condition && p.condition !== "new" && <Badge tone="warn">{CONDITION[p.condition as keyof typeof CONDITION]}</Badge>}</p></div></li>;
}
export function CompanyRow({ c, regions = [], children }: { c: Row; regions?: Row[]; children?: React.ReactNode }) {
  return <li className="card card-link flex gap-4"><Tile text={initials(c.name)} look="gold" /><div className="min-w-0 grow"><div className="flex flex-wrap items-center gap-2"><h3 className="text-[1.1rem]"><Link href={`/companies/${c.slug}`} className="cover hover:underline">{c.name}</Link></h3>{c.international && <Abroad from={c.country_code} />}<Level level={c.verification_level} />{c.institution_status === "pending" && <Badge tone="warn">Institution not confirmed</Badge>}</div>
    {c.tagline && <p className="mt-0.5">{c.tagline}</p>}<p className="mt-0.5 text-soft"><Flag code={c.country_code} className="mr-1.5 inline-block align-[-.2em]" />{[[c.city, regions.find((r) => r.id === c.region_id)?.name, countryName(c.country_code)].filter(Boolean).join(", "), ...(c.company_types ?? []).map((x: string) => COMPANY_TYPE[x as keyof typeof COMPANY_TYPE] ?? words(x))].filter(Boolean).join(" · ")}</p>{children}</div></li>;
}
export function InvestorRow({ i }: { i: Row }) {
  return <li className="card card-link flex gap-4"><Tile text={initials(i.name)} look="green" /><div className="min-w-0 grow"><div className="flex flex-wrap items-center gap-2"><h3 className="text-[1.1rem]"><Link href={`/investment/${i.slug}`} className="cover hover:underline">{i.name}</Link></h3><Badge tone="info">{INVESTOR[i.kind as keyof typeof INVESTOR]}</Badge>{i.checked_on && <Badge tone="good">Facts checked {day(i.checked_on)}</Badge>}</div><p className="mt-1 line-clamp-2 max-w-3xl">{i.about}</p>
    <p className="mt-0.5 text-soft">{[i.instruments?.map(words).join(", "), i.amount_max && `${money(i.amount_min, i.currency)} to ${money(i.amount_max, i.currency)}`, i.next_intake && `Next intake ${day(i.next_intake)}`].filter(Boolean).join(" · ")}</p></div></li>;
}
export const LessonRow = ({ l, n }: { l: Row; n?: number }) => <li><Link href={`/learn/${l.slug}`} className="flex gap-4 rounded-[8px] px-3 py-3.5 hover:bg-sky">{n && <span className="font-head w-6 shrink-0 text-right font-semibold text-bronze">{n}</span>}<span><span className="block font-semibold">{l.title}</span><span className="text-soft">{l.summary}{l.minutes ? ` ${plural(l.minutes, "minute")}.` : ""}</span></span></Link></li>;
export const Found = ({ n, what, more }: { n: number; what: [string, string]; more?: boolean }) => <p className="mb-4 font-semibold" role="status">{more && "More than "}{count(n)} {n === 1 ? what[0] : what[1]}</p>;
export { CATEGORY };
