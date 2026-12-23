import { Out } from "./ui";

/** Official South African places to look when we have no listing of a kind, so nobody leaves with nothing. Opened and read on 23 December 2026. */
const PLACES: Record<string, [name: string, url: string, what: string][]> = {
  work: [["SA Youth", "https://sayouth.mobi/Home/Index/EN", "Jobs, learnerships and training for young people. Free to join, and free of data charges."]],
  scholarship: [["NSFAS", "https://www.gov.za/services/tertiary-education/apply-financial-assistance-national-student-financial-aid-scheme-nsfas", "Government money to study at a public university or TVET college. Check the dates first."]],
  business: [["National Youth Development Agency", "https://www.nyda.gov.za", "Grants, vouchers, training and mentors for young business owners."], ["SEDFA", "https://www.sedfa.org.za", "Loans, coaching and training for small businesses and co-operatives."]],
};
const FOR: Record<string, string[]> = { work: ["work"], funding: ["business", "scholarship"], support_programme: ["business", "work"], youth: ["work", "scholarship", "business"] };
export function OfficialPlaces({ kind }: { kind: string }) {
  const list = (FOR[kind] ?? []).flatMap((k) => PLACES[k]);
  return list.length ? <section className="mt-6"><h2 className="text-[1.15rem]">Official places to look now</h2><ul className="rows mt-2">{list.map(([name, url, what]) => <li key={url} className="py-3"><Out href={url} className="link font-semibold">{name}</Out><p className="text-soft">{what}</p></li>)}</ul><p className="mt-3 text-[.95rem] text-soft">These are government services in South Africa, not part of Afrivexis. You never have to pay to apply.</p></section> : null;
}
