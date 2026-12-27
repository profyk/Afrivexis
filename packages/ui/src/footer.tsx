import Link from "./link";
import type { Row } from "@afrivexis/shared";
import { choices, meta, site } from "./lib/server";
import { Preferences } from "./preferences";
import { Out } from "./ui";

/** A heading with its links. The last part of a link names the feature that must be switched on. */
export type LinkGroup = [heading: string, links: [href: string, label: string, feature?: string][]];

/** The small footer of the admin panel and the merchant portal. */
export async function SlimFooter({ links }: { links: [string, string][] }) {
  const { lang, low } = await choices();
  return <footer className="on-navy beside mt-16 bg-navy text-white"><div aria-hidden="true" className="weave" /><div className="wrap flex flex-wrap items-center justify-between gap-x-10 gap-y-4 py-6"><Preferences lang={lang} low={low} />
    <ul className="flex flex-wrap gap-x-6">{links.map(([href, l]) => <li key={href}><Link href={href} className="inline-block py-1.5 hover:underline">{l}</Link></li>)}</ul></div></footer>;
}

/** The large footer of the platform and the company website. Links that staff add go under the last heading. */
export async function WideFooter({ groups }: { groups: LinkGroup[] }) {
  const [{ fields: f }, { features }, { lang, low }] = await Promise.all([site(), meta(), choices()]);
  return <footer className="on-navy mt-16 bg-navy text-white"><div aria-hidden="true" className="weave" /><div className="wrap py-10">
    <div className="grid grid-cols-2 gap-8 md:grid-cols-4">{groups.map(([h, links], n) => <div key={h}><h2 className="text-[1rem] text-gold">{h}</h2><ul className="mt-2">{links.filter(([, , k]) => !k || features[k]).map(([href, l]) => <li key={href}><Link href={href} className="inline-block py-1.5 hover:underline">{l}</Link></li>)}{n === groups.length - 1 && (f["footer.links"] ?? []).map((l: Row) => <li key={l.url}><a href={l.url} className="inline-block py-1.5 hover:underline">{l.title ?? l.label}</a></li>)}</ul></div>)}</div>
    <div className="mt-8 border-t border-white/25 pt-6"><Preferences lang={lang} low={low} /></div>
    <div className="mt-6 flex flex-wrap justify-between gap-x-10 gap-y-3 text-[.925rem] text-[#d5def0]">
      <div><p className="font-head font-semibold text-white">Afrivexis. Connecting Africa to Opportunity</p><p className="mt-1 max-w-xl">{f["company.legal_name"] ? `${f["company.legal_name"]}${f["company.registration_number"] ? `, registration number ${f["company.registration_number"]}` : ""}. ${f["company.address"] ?? ""}` : f["company.pending_note"]}</p></div>
      {!!f["footer.social"]?.length && <ul className="flex flex-wrap gap-4">{f["footer.social"].map((s: Row) => <li key={s.url}><Out href={s.url} className="underline">{s.title ?? s.label}</Out></li>)}</ul>}
      <p>Afrivexis shares information. It does not give legal, tax or investment advice.</p>
    </div>
  </div></footer>;
}
