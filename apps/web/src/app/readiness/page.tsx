import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { day, type Row } from "@afrivexis/shared";
import { Badge, Note, Out, PageHead } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Are you ready to tender?", description: "The papers buyers usually ask for in South Africa, what each one is, and where to get it.", alternates: { canonical: "/readiness" } };
export default async function Readiness() {
  const r = await need("/readiness?country=ZA");
  return <div className="wrap max-w-4xl py-8"><PageHead title="Are you ready to tender?" intro="These are the papers South African public buyers usually ask for."><Link className="btn btn-main" href="/orgs">Check your own business</Link></PageHead><ul className="rows">{r.items.map((i: Row) => <li key={i.id} className="py-4"><div className="flex flex-wrap items-center gap-2"><h2 className="text-[1.1rem]">{i.title}</h2>{i.needed && <Badge tone={i.needed === "always" || i.needed === "usually" ? "warn" : "plain"}>{String(i.needed).replace(/_/g, " ")}</Badge>}</div><p className="mt-1">{i.guidance}</p>{i.official_url && <p className="mt-1"><Out href={i.official_url}>Official website</Out>{i.checked_on && <span className="text-soft"> Checked {day(i.checked_on)}</span>}</p>}</li>)}</ul><div className="mt-8"><Note>{r.note}</Note></div></div>;
}
