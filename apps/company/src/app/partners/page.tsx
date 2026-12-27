import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { words, type Row } from "@afrivexis/shared";
import { Empty, Out, PageHead } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Partners", description: "Organisations that work with Afrivexis, and how to join them.", alternates: { canonical: "/partners" } };
export default async function Partners() {
  const l = await need<Row[]>("/meta/partners");
  return <div className="wrap max-w-4xl py-8"><PageHead title="Partners" intro="We only list a partner after an agreement is signed."><Link className="btn btn-main" href="/contact?topic=partnership">Work with us</Link></PageHead>{l.length ? <ul className="rows">{l.map((p) => <li key={p.id} className="py-4"><h2 className="text-[1.15rem]"><Out href={p.website}>{p.name}</Out></h2><p className="text-soft">{words(p.kind)}</p><p>{p.summary}</p></li>)}</ul> : <Empty title="Our first partners will appear here"><p>We work with chambers, development agencies, universities, banks, telecoms companies and data providers.</p></Empty>}</div>;
}
