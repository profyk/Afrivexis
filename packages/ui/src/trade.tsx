import { day, type Row } from "@afrivexis/shared";
import Link from "./link";
import { Badge, Note, Out } from "./ui";

const names = new Intl.DisplayNames(["en"], { type: "region" });
export const lands = (codes: string[]) => new Intl.ListFormat("en").format(codes.map((c) => names.of(c) ?? c).sort((a, b) => a.localeCompare(b)));
const paper = (proof: string) => `${/^A/.test(proof) ? "an" : "a"} ${proof}`;
export const TradeRule = ({ r }: { r: Row }) => <li className="py-3.5"><strong className="block">{r.title}{r.country_code && <span className="font-normal text-soft"> ({names.of(r.country_code)})</span>}</strong><p>{r.body} <Out href={r.source_url}>Read the official page</Out></p></li>;

/** What an African agreement may change for goods made in one country and sent to others. Says "may", never a rate: the customs office decides. */
export function TradeRoute({ t, proof = [], seller }: { t: Row; proof?: string[]; seller?: string }) {
  if (!t.made_in) return <Note title="Ask where it is made">African trade agreements can lower customs duty on goods made in Africa. {seller ?? "The seller"} has not said where this is made.</Note>;
  if (!t.african) return <Note title="African agreements do not lower the duty on this">They cover goods made in Africa, and this is made in {names.of(t.made_in)}. Expect the normal customs duty of your country.</Note>;
  return <div className="space-y-4">{t.areas.map((a: Row) => <div key={a.code} className="box"><div className="flex flex-wrap items-center gap-2"><h3 className="text-[1.1rem]">{a.name}</h3><Badge tone="good">{a.kind === "customs_union" ? "No customs duty between members" : "May lower customs duty"}</Badge></div>
    <p className="mt-2">From {names.of(t.made_in)} to {lands(a.countries)}. {a.lowers}</p><p className="mt-2">{a.needs}</p>{a.proof && (proof.includes(a.code) ? <p className="mt-2 font-semibold">{seller ?? "The seller"} says it can give {paper(a.proof)}. Ask to see it.</p> : seller && <p className="mt-2">Ask {seller} for {paper(a.proof)} before you order.</p>)}
    <p className="mt-2 text-[.95rem] text-soft"><Out href={a.source_url}>Official source</Out>, checked on {day(a.checked_on)}</p></div>)}
    {!!t.none.length && <Note title={`We found no agreement in use for ${lands(t.none)}`}>Expect the normal customs duty there. Other agreements between neighbours, such as EAC, COMESA or ECOWAS, may still help, so ask the customs office.</Note>}</div>;
}
export const TradeNotAdvice = () => <p className="text-[.95rem] text-soft">This is information, not customs or legal advice. The customs office of the country the goods enter decides. <Link className="link" href="/trade">See the African trade rules</Link></p>;
