import type { Metadata } from "next";
import { AFRICA, CONDITION, opts, query, type PageOf, type Row } from "@afrivexis/shared";
import { Filters, Pick } from "../filters";
import Link from "../link";
import { Found, ProductCard } from "../lists";
import { Empty, PageHead, Pager } from "../ui";
import { meta, need, site } from "../lib/server";

type P = { searchParams: Promise<Record<string, string | undefined>> };
export const metadata: Metadata = { title: "Products and machinery", description: "Find goods and machinery from African suppliers first, then from checked sellers in other parts of the world.", alternates: { canonical: "/products" } };
const KEYS = ["q", "sector_id", "delivers_to", "condition", "origin"], GRID = "grid gap-4 sm:grid-cols-2 xl:grid-cols-3";
/** African suppliers always fill the first places, so a buyer sees them before anyone from abroad. */
export default async function Products({ searchParams }: P) {
  const p = await searchParams, f = Object.fromEntries(KEYS.map((k) => [k, p[k]]).filter(([, v]) => v));
  const [m, s, list] = await Promise.all([meta(), site(), need<PageOf & { africa: number; international: number }>(`/products${query({ ...f, page: p.page, size: 24 })}`)]);
  const n = new Intl.DisplayNames(["en"], { type: "region" }), byName = (a: Row, b: Row) => a.label.localeCompare(b.label), local = list.items.filter((x) => !x.international), world = list.items.filter((x) => x.international), open = m.features.international_sellers;
  return <div className="wrap py-8"><PageHead title="Products and machinery" intro={s.fields["products.intro"]}>{open && <Link className="btn btn-line" href="/sell-to-africa">Sell to Africa</Link>}</PageHead>
    <div className="finder"><Filters action="/products" search={{ value: p.q, label: "What do you need?" }} active={Object.keys(f).some((k) => k !== "q")}>
      <Pick name="sector_id" label="Sector" value={p.sector_id} options={m.sectors.map((x: Row) => ({ value: x.id, label: x.name })).sort(byName)} /><Pick name="delivers_to" label="Delivers to" value={p.delivers_to} options={AFRICA.map((c) => ({ value: c, label: n.of(c) ?? c })).sort(byName)} />
      <Pick name="condition" label="Condition" value={p.condition} options={opts(CONDITION)} />{open && <Pick name="origin" label="Where the seller is" value={p.origin} options={opts({ africa: "In Africa", international: "Outside Africa" })} any="Everywhere, Africa first" />}
    </Filters><div className="min-w-0"><Found n={list.total} more={list.more} what={["product", "products"]} />
      {!!local.length && <section><h2 className="mb-4">From African suppliers</h2><ul className={GRID}>{local.map((x) => <ProductCard key={x.id} p={x} />)}</ul></section>}
      {!!world.length && <section className={local.length ? "mt-10" : ""}><h2>From international sellers</h2><p className="mb-4 mt-1 max-w-2xl text-soft">{!list.africa && p.origin !== "international" && "No African supplier matches this search yet. "}We checked each company. Shipping, customs duty and VAT usually come on top of the price.</p><ul className={GRID}>{world.map((x) => <ProductCard key={x.id} p={x} />)}</ul></section>}
      {!list.items.length && <Empty title="No product matches yet"><p>Try fewer words, or <Link className="link" href="/companies">look for a company</Link> and ask what it can supply.</p></Empty>}
      <Pager page={list.page} size={list.size} total={list.total} href={(x) => `/products${query({ ...f, page: x })}`} /></div></div></div>;
}
