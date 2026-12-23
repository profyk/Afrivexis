import { day, figure, GAP_KIND, sectorIcon, sides, type Row } from "@afrivexis/shared";
import Link from "./link";
import { Tile } from "./icon";
import { Out } from "./ui";

/** Two amounts under each other, drawn to the same scale. The words and numbers say the same as the bars. */
export function Compare({ pair, small }: { pair: [Row, Row]; small?: boolean }) {
  const top = Math.max(pair[0].amount, pair[1].amount) || 1;
  return <dl className={small ? "space-y-2" : "space-y-4"}>{pair.map((f, i) => <div key={f.label} title={`${f.label}: ${figure(f)}${f.year ? `, ${f.year}` : ""}`} className="grid grid-cols-[1fr_auto] items-baseline gap-x-4"><dt className={small ? "text-[.95rem] text-soft" : ""}>{small ? SHORT[f.side] : f.label}</dt><dd className={`font-head shrink-0 font-semibold tabular-nums ${small ? "" : "text-[1.25rem]"}`}>{figure(f)}</dd>
    <dd aria-hidden="true" className={`col-span-2 mt-1 min-w-1 rounded-r-[4px] ${small ? "h-2" : "h-3"} ${i ? "bg-keep" : "bg-leave"}`} style={{ width: `${Math.max(0.5, f.amount / top * 100)}%` }} /></div>)}</dl>;
}
const SHORT: Record<string, string> = { buys: "We buy", sells: "We sell", raw: "Sold raw", made: "Sold processed" };
export const Source = ({ f }: { f: Row }) => <p className="text-[.925rem] text-soft">{f.estimate && <strong className="font-semibold">An estimate. </strong>}{f.year ? `${f.year}. ` : ""}<Out href={f.source_url}>{f.source_name}</Out>, checked on {day(f.checked_on)}</p>;

export function GapCard({ g, level = 2 }: { g: Row; level?: 2 | 3 }) {
  const { pairs, single } = sides(g.figures), H = `h${level}` as const;
  return <li className="card card-link flex flex-col gap-4 lg:p-5"><div className="flex items-start gap-4"><Tile icon={sectorIcon(g.industry_code)} look={g.kind === "need" ? "teal" : g.kind === "raw" ? "green" : "gold"} /><div className="min-w-0"><p className="text-[.925rem] text-soft">{GAP_KIND[g.kind]}</p><H className="text-[1.15rem]"><Link href={`/gaps/${g.slug}`} className="cover hover:underline">{g.title}</Link></H></div></div>
    <p>{g.summary}</p><div className="mt-auto">{pairs[0] ? <Compare pair={pairs[0]} small /> : single[0] && <p><strong className="font-head block text-[1.5rem] font-semibold">{figure(single[0])}</strong><span className="text-soft">{single[0].label}{single[0].estimate && ". An estimate"}</span></p>}</div></li>;
}
/** The gaps of one industry, for its own page. */
export const GapsIn = ({ gaps, sector, name }: { gaps: Row[]; sector: string; name: string }) => !gaps.length ? null : <section className="mt-10"><div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1"><h2>Gaps to fill in {name.toLowerCase()}</h2><Link className="link" href={gaps.length > 3 ? `/gaps?sector=${sector}` : "/gaps"}>{gaps.length > 3 ? `See all ${gaps.length}` : "See every gap"}</Link></div><ul className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">{gaps.slice(0, 3).map((g) => <GapCard key={g.id} g={g} level={3} />)}</ul></section>;
export const NoPromise = () => <p className="max-w-3xl text-[.95rem] text-soft">These are facts to start your own thinking, not advice and not a promise that you will earn. Large figures show how much is bought, not how much you can sell. Test with real buyers before you spend, and never put in money you cannot afford to lose.</p>;
