import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import type { Row } from "@afrivexis/shared";
import { Empty, Facts, PageHead } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Our offices", alternates: { canonical: "/offices" } };
export default async function Offices() {
  const l = await need<Row[]>("/meta/offices"), n = new Intl.DisplayNames(["en"], { type: "region" });
  return <div className="wrap max-w-4xl py-8"><PageHead title="Our offices" />{l.length ? <ul className="rows">{l.map((o) => <li key={o.id} className="py-5"><h2 className="text-[1.2rem]">{o.name}</h2><p className="mb-3 text-soft">{o.region}</p><Facts items={[["Address", [o.address, o.city, n.of(o.country_code)].filter(Boolean).join(", ")], ["Serves", o.covers.map((c: string) => n.of(c)).join(", ")], ["Hours", o.hours], ["Email", o.email], ["Phone", o.phone]]} /></li>)}</ul> : <Empty title="We work online for now"><p>Offices appear here when they open. <Link className="link" href="/contact">Contact us</Link> any time.</p></Empty>}</div>;
}
