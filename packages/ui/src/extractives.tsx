import { count, day, EXTRACTIVE_WORK, EXTRACTIVE_HANDOVER, offerLabels, VOLUME, type Row } from "@afrivexis/shared";
import { Tile } from "./icon";
import Link from "./link";
import { price } from "./lists";
import { CompanyLevel, Papers } from "./transport";
import { Badge, Note } from "./ui";

export const work = (a: Row) => EXTRACTIVE_WORK[a.activity as keyof typeof EXTRACTIVE_WORK];
/** The kinds of work a paper is for, in words. */
export const worksFor = (n: Row) => n.activities.length === Object.keys(EXTRACTIVE_WORK).length ? "All of this work" : n.activities.map((k: string) => EXTRACTIVE_WORK[k as keyof typeof EXTRACTIVE_WORK] ?? k).join(", ");
export const amount = (a: Row) => a.monthly_volume ? `${count(a.monthly_volume)} ${VOLUME[a.volume_unit as keyof typeof VOLUME]} a month` : null;
export const handover = (a: Row) => a.delivery ? EXTRACTIVE_HANDOVER[a.delivery as keyof typeof EXTRACTIVE_HANDOVER] : null;
export const WorkIcon = ({ field, big }: { field: string; big?: boolean }) => <Tile icon={field === "oil_gas" ? "flame-outline" : "layers-outline"} look={field === "oil_gas" ? "clay" : "navy"} big={big} />;
export function ExtractiveRow({ a }: { a: Row }) {
  return <li className="card card-link flex gap-4"><span className="max-sm:hidden"><WorkIcon field={a.field} /></span><div className="min-w-0 grow"><div className="flex flex-wrap items-center gap-2 text-[.925rem]"><span className="font-semibold text-bronze">{work(a)}</span><Badge tone="good">Papers confirmed</Badge></div>
    <h3 className="mt-1.5 text-[1.1rem]"><Link href={`/mining-oil-gas/${a.id}`} className="cover hover:underline">{a.title}</Link></h3>
    <p className="mt-0.5 text-soft">{[offerLabels(a.activity, a.offers), a.grade, a.place, amount(a) && `up to ${amount(a)}`].filter(Boolean).join(" · ")}</p>
    <p className="mt-2 flex flex-wrap items-center gap-2"><span className="font-semibold">{price(a)}</span><span className="text-soft">{a.company}</span><CompanyLevel level={a.verification_level} /></p></div></li>;
}

const MINERALS = ["Ask for a test report from an independent laboratory, not older than the batch you buy. Better, take your own sample and have it tested.", "Agree in writing on the quality, the moisture, and what happens to the price when a load is below it.", "Pay for what the weighbridge shows, and keep the ticket for every truck.", "Ask to see the mining right or permit of the mine again. Mining without one is a crime, and the load can be taken."];
const SERVICE = ["Phone two earlier clients, on numbers you found yourself.", "Ask for the letter of good standing on the day the work starts. You may have to pay when a worker of theirs gets hurt.", "Agree in writing on the work, the dates and who is responsible for safety.", "Pay for finished stages, not everything first."];
const FUEL = ["Phone the Department of Mineral and Petroleum Resources, on 012 444 3000, and ask whether the licence is still valid.", "Be careful with a price far below the others. Mixed or stolen fuel is often cheap.", "Read the meter on the truck before and after, and take a sample while the driver is there.", "Never pay a fee to “release”, store or inspect fuel that you have not seen."];
/** What to do before money moves, for exactly this kind of work. */
const CHECKS: Record<string, string[]> = {
  own_minerals: MINERALS, traded_minerals: MINERALS, mining_services: SERVICE, oil_gas_services: SERVICE, fuel_bulk: FUEL,
  blasting: ["Ask to see the blasting certificate and the permits again on the day.", "Agree who warns the neighbours, closes the road and gives the all-clear.", ...SERVICE.slice(1, 3)],
  mine_equipment: ["Ask for the test certificate, and check it with the body that gave it.", "See the machine work, or pay an independent inspector, before you pay the full price.", "Check the serial number, so that you do not buy something stolen.", "Ask who repairs it, and where the parts come from."],
  precious_work: ["Phone the diamond and precious metals regulator, on 011 223 7000, to confirm the licence.", "Give metal or stones only against a signed receipt with the weight and a description.", "This company offers a service. If it offers to sell you gold or rough diamonds, stop and report it to us."],
  fuel_station: ["Look for the licence on the wall. It must be where you can read it.", "Keep the slip. You need it if the fuel damages your engine."],
  lpg: ["Check that the cylinder is sealed, and weigh it if you can.", "Do not buy a cylinder that is rusted, dented or painted over.", "Keep cylinders outside and upright."],
  gas_installing: ["Ask for the practitioner’s registration card, and confirm the number with SAQCC Gas.", "Get a certificate of conformity before you use the gas. Your insurer may ask for it."],
  fuel_storage: ["Visit the depot, and phone it on a number you found yourself.", "Never pay a storage or inspection fee to somebody who sells you fuel in the same deal.", "Confirm the licence with the National Energy Regulator, on 012 401 4600."],
};
export const checksFor = (activity: string) => CHECKS[activity] ?? SERVICE;
export const NotAdvice = () => <p className="mt-3 text-[.95rem] text-soft">Information, not legal advice. We confirmed these papers with the office that gave them. That says nothing about the quality of the goods, or whether a deal is good for you.</p>;
export function CompanyExtractives({ x }: { x: Row }) {
  return <section><h2 className="mb-3">Mining, oil and gas</h2>{x.adverts.length ? <ul className="rows">{x.adverts.map((a: Row) => <ExtractiveRow key={a.id} a={a} />)}</ul> : <Note tone="warn" title="Licence not confirmed">We have not confirmed a mining, fuel or gas licence for this company. Ask for it, and check it with the office that gave it, before you pay. <Link className="link" href="/mining-oil-gas/rules">See which papers it needs</Link></Note>}
    {!!x.papers.length && <details className="mt-4"><summary className="inline-block py-1.5 font-semibold text-blue">Papers we confirmed ({x.papers.length})</summary><Papers list={x.papers} /><NotAdvice /></details>}</section>;
}
export const readOn = (r: Row) => `We read it on ${day(r.checked_on)}, and read it again by ${day(r.check_again_on)}.`;
