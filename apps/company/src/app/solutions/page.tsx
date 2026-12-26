import type { Metadata } from "next";
import { site } from "@afrivexis/ui/lib/server";
import Link from "@afrivexis/ui/link";
import { PageHead } from "@afrivexis/ui/ui";
import { Cards } from "@/components/cards";

export const metadata: Metadata = { title: "Products and services", description: "What Afrivexis offers people, businesses, governments, institutions and investors.", alternates: { canonical: "/solutions" } };

export default async function Solutions() {
  const { fields: f } = await site();
  return <div className="wrap py-8">
    <PageHead title="Products and services" intro={f["corporate.solutions_intro"]}><Link className="btn btn-main" href="/contact?topic=partnership">Talk to us</Link></PageHead>
    <section><h2>What we build</h2><Cards items={f["corporate.products"]} /></section>
    <section className="mt-12"><h2>Solutions for your organisation</h2><Cards items={f["corporate.solutions"]} /></section>
    <p className="mt-10">Prices are on the <Link className="link" href="/pricing">plans page</Link>. Searching and learning are free.</p>
  </div>;
}
