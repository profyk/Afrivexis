import type { Metadata } from "next";
import type { Row } from "@afrivexis/shared";
import { FounderCard } from "@afrivexis/ui/founder";
import { JsonLd } from "@afrivexis/ui/json-ld";
import { COMPANY, SITE } from "@afrivexis/ui/lib/env";
import { meta, site } from "@afrivexis/ui/lib/server";
import Link from "@afrivexis/ui/link";
import { Cards, Ticks } from "@/components/cards";

export const metadata: Metadata = { alternates: { canonical: "/" } };

export default async function Home() {
  const [{ fields: f }, { countries }] = await Promise.all([site(), meta()]);
  return <>
    <section className="on-navy overflow-hidden bg-navy text-white">
      <div className="wrap grid items-center gap-x-10 pb-12 pt-10 md:grid-cols-[1.25fr_.75fr] lg:py-14">
        <div>
          <h1 className="max-w-2xl text-[clamp(2.1rem,1.4rem+3.2vw,3.4rem)] text-white">{f["corporate.title"]}</h1>
          <p className="mt-4 max-w-xl text-[1.1rem] text-[#dbe4f5]">{f["corporate.intro"]}</p>
          <div className="mt-7 flex flex-wrap gap-3">
            <a href={SITE} className="btn btn-gold">Open the platform</a>
            <Link href="/solutions" className="btn border-white/50 text-white hover:bg-white/10">See what we offer</Link>
          </div>
        </div>
        <figure className="skip-low max-md:mt-8"><img src="/brand/africa.svg" alt="" width={612} height={638} className="mx-auto h-auto w-full max-w-44 sm:max-w-72 lg:max-w-[24rem]" /></figure>
      </div>
      <div aria-hidden="true" className="weave" />
    </section>

    <section className="wrap grid gap-10 py-14 md:grid-cols-2">
      <div><h2>Our mission</h2><p className="font-head mt-4 text-[1.2rem] font-medium leading-snug text-head">{f["about.mission"]}</p></div>
      <div><h2>Our vision</h2><p className="font-head mt-4 text-[1.2rem] font-medium leading-snug text-head">{f["about.vision"]}</p></div>
    </section>

    <section className="bg-mist py-14"><div className="wrap">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1"><h2>What we build</h2><Link className="link" href="/solutions">All products and services</Link></div>
      <Cards items={f["corporate.products"]?.slice(0, 6)} />
    </div></section>

    {!!countries.length && <section className="wrap py-14">
      <h2>Built for {countries.length} African countries</h2>
      <p className="mt-3 max-w-2xl">{f["corporate.market"]}</p>
      <p className="mt-5"><Link href="/africa" className="btn btn-line">Where we work</Link></p>
    </section>}

    <section className="wrap pb-14"><h2>What we promise</h2><Ticks items={f["about.promises"]} /></section>

    <div className="wrap max-w-5xl"><FounderCard fields={f} /></div>

    <section className="wrap pt-14"><div className="on-navy overflow-hidden rounded-[14px] bg-navy text-white">
      <div aria-hidden="true" className="weave" />
      <div className="px-6 py-9 md:px-10">
        <h2 className="text-white">Work with us</h2>
        <p className="mt-3 max-w-2xl text-[#dbe4f5]">For partners, institutions, investors and the press.</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link href="/contact?topic=partnership" className="btn btn-gold">Contact us</Link>
          <Link href="/investors" className="btn border-white/50 text-white hover:bg-white/10">Investor relations</Link>
        </div>
      </div>
    </div></section>

    <JsonLd data={{
      "@type": "Organization", name: "Afrivexis", url: COMPANY || SITE, logo: `${COMPANY || SITE}/icon-512.png`, slogan: "Connecting Africa to Opportunity", description: f["corporate.intro"],
      ...(f["company.legal_name"] && { legalName: f["company.legal_name"] }),
      ...(f["founder.name"] && { founder: { "@type": "Person", name: f["founder.name"], jobTitle: f["founder.role"] } }),
      ...(f["contact.email"] && { contactPoint: { "@type": "ContactPoint", contactType: "customer support", email: f["contact.email"] } }),
      ...(f["footer.social"]?.length && { sameAs: f["footer.social"].map((s: Row) => s.url) }),
    }} />
  </>;
}
