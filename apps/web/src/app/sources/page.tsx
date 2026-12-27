import type { Metadata } from "next";
import { countryName, day, words, type Row } from "@afrivexis/shared";
import { need } from "@afrivexis/ui/lib/server";
import Link from "@afrivexis/ui/link";
import { Empty, Out, PageHead } from "@afrivexis/ui/ui";

export const metadata: Metadata = { title: "Our sources", description: "Where the notices, facts and figures on Afrivexis come from, and how we check each source.", alternates: { canonical: "/sources" } };

/** What a source is used for, in the words of a visitor. */
const USED: Record<string, string> = {
  opportunity: "opportunities", headline: "news", story: "merchant stories", guide: "guides", trade_area: "trade agreements", trade_member: "trade agreements", trade_rule: "trade rules",
  industry_fact: "industry facts", gap_fact: "gaps to fill", mineral: "minerals", mineral_place: "minerals", country_figure: "country figures",
};
const STEPS = [
  ["The website is real", "We open it, and we keep the page that shows who runs it."],
  ["We may use it", "We read its terms and record what they allow."],
  ["We copied it right", "We compare what we show with the original."],
  ["We look again", "A confirmation ends after 3 to 12 months. Then a person checks the source again."],
];

export default async function Sources() {
  const list = await need<Row[]>("/sources");
  return <div className="wrap max-w-4xl py-8"><PageHead title="Our sources" intro="Where the notices, facts and figures on Afrivexis come from." />
    <section><h2>How we check a source</h2><ol className="mt-4 grid gap-4 sm:grid-cols-2">{STEPS.map(([title, text], i) => <li key={title} className="card !p-5"><p className="font-semibold">{i + 1}. {title}</p><p className="mt-1 text-soft">{text}</p></li>)}</ol></section>
    <section className="mt-10"><h2>Confirmed sources</h2>{list.length ? <ul className="rows mt-3">{list.map((s) => { const used = [...new Set((s.kinds as string[]).map((k) => USED[k] ?? words(k)))]; return <li key={s.name} className="py-4"><p className="font-semibold"><Out href={s.url}>{s.name}</Out></p>
      <p className="text-soft">{words(s.authority_type)}, {s.country_code ? countryName(s.country_code) : "several countries"}. Confirmed on {day(s.confirmed_at)}.</p>{!!used.length && <p>Used for {used.join(", ")}.</p>}{s.attribution && <p className="text-soft">{s.attribution} {s.licence_url && <Out href={s.licence_url}>Licence</Out>}</p>}{s.known_gaps && <p className="text-soft">What it leaves out: {s.known_gaps}</p>}</li>; })}</ul>
      : <div className="mt-3"><Empty title="We are confirming our first sources"><p>Each one appears here once a person has checked it. Until then, use the link on each page to read the original.</p></Empty></div>}</section>
    <section className="mt-10"><h2>Did you find a mistake?</h2><p className="mt-2">Press “Report” on the page, or <Link className="link" href="/contact">write to us</Link>. A person reads it and answers.</p></section></div>;
}
