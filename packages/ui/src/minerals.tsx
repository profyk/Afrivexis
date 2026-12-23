import { type Look } from "@afrivexis/shared";
import { Tile } from "./icon";
import type { Mineral } from "./lib/minerals";
import Link from "./link";
import { Badge } from "./ui";

export const MINERAL_KIND: Record<string, string> = { precious: "Precious metals", gem: "Gemstones", metal: "Metals for industry", energy: "Energy", everyday: "Building, farming and home", care: "Handle with care" };
const LOOKS: Record<string, Look> = { precious: "gold", gem: "teal", metal: "navy", energy: "clay", everyday: "green", care: "clay" };
const names = new Intl.DisplayNames(["en"], { type: "region" });
const SHORT: Record<string, string> = { CD: "DR Congo", CG: "Republic of the Congo" };
export const land = (code: string) => SHORT[code] ?? names.of(code) ?? code;
/** "Jewellery, watch glass": only the first starts with a capital letter. */
const list = (x: string[]) => x.map((u, i) => i && /^[A-Z][a-z]/.test(u) ? u[0].toLowerCase() + u.slice(1) : u).join(", ");
export const picture = (file: string) => `/minerals/${file}.webp`;
export const MineralIcon = ({ kind }: { kind: string }) => <Tile big icon="diamond-outline" look={LOOKS[kind] ?? "navy"} />;

/** With a country chosen, the card says where in that country. */
export function MineralCard({ m, country }: { m: Mineral; country?: string }) {
  const p = m.pictures[0], here = m.places.find((x) => x.country_code === country), first = m.places.slice(0, 4).map((x) => land(x.country_code)), more = m.places.length - first.length;
  return <li className="card card-link flex flex-col overflow-hidden !p-0">{p ? <img src={picture(p.file)} alt={p.alt} width={800} height={600} loading="lazy" decoding="async" className="skip-low aspect-[4/3] w-full bg-mist object-cover" /> : <span className="skip-low flex aspect-[4/3] w-full items-center justify-center bg-mist"><MineralIcon kind={m.kind} /></span>}
    <div className="flex grow flex-col p-4"><h2 className="!text-[1.15rem]"><Link href={`/minerals/${m.slug}`} className="cover hover:underline">{m.name}</Link></h2>{m.also && <p className="text-[.925rem] text-soft">{m.also}</p>}
      <p className="mt-1.5">{list(m.uses.slice(0, 2))}</p><p className="mt-1.5 text-soft">{here ? here.place : `${first.join(", ")}${more > 0 ? ` and ${more} more` : ""}`}</p>{m.kind === "care" && <p className="mt-auto pt-3"><Badge tone="warn">Dangerous: do not touch</Badge></p>}</div></li>;
}
