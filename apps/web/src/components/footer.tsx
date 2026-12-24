import Link from "@afrivexis/ui/link";
import type { Row } from "@afrivexis/shared";
import { Preferences } from "@afrivexis/ui/preferences";
import { CONNECTED } from "@afrivexis/ui/lib/env";
import { choices, meta, site } from "@afrivexis/ui/lib/server";
import { Out } from "@afrivexis/ui/ui";

export async function Footer() {
  const [{ fields: f }, { features }, { lang, low }] = await Promise.all([site(), meta(), choices()]);
  const groups: [string, [string, string, string?][]][] = [
    ["Find", [["/opportunities?category=procurement", "Tenders"], ["/opportunities?category=funding", "Grants and scholarships"], ["/opportunities?category=work", "Jobs and learnerships"], ["/opportunities?category=community_project", "Development projects"], ["/companies", "Companies", "companies"], ["/products", "Products and machinery", "companies"], ["/farmers", "Buy from farmers", "farming"], ["/transport", "Find transport", "transport"], ["/mining-oil-gas", "Mining, oil and gas", "extractives"], ["/trade", "African trade rules", "trade_rules"], ["/work", "Sites and finished work", "showcases"], ["/investment", "Investors", "investor_directory"], ["/events", "Events", "events"]]],
    ["Learn", [["/start", "Start here"], ["/youth", "Young people", "youth"], ["/future", "Shape your future"], ["/gaps", "Gaps to fill", "gaps"], ["/money", "Money skills"], ["/learn", "Lessons"], ["/minerals", "Africa’s minerals", "minerals"], ["/credit", "Get the credit you deserve", "credit"], ["/news", "Tutorials and news", "stories"], ["/campaigns", "Money campaigns", "campaigns"], ["/guides", "Country guides", "research"], ["/countries", "Country figures", "country_figures"], ["/readiness", "Tender readiness", "readiness"]]],
    ["Work with us", [["/portal", "Become a merchant or investor"], ["/sell-to-africa", "Sell to Africa from abroad", "international_sellers"], ["/governments", "Governments", "official_publishers"], ["/institutions", "Institutions"], ["/partners", "Partners"], ["/pricing", "Plans"], ["/offices", "Our offices"], ["/contact", "Contact us"]]],
    ["Trust", [["/about", "About Afrivexis"], ["/verification", "How we check"], ["/safety", "Stay safe"], ["/legal/job-rules", "Job rules", "projects"], ["/transport/rules", "Rules for transport", "transport"], ["/mining-oil-gas/rules", "Rules for mining and fuel", "extractives"], ["/farmers/rules", "Rules for farmers", "farming"], ["/results", "Our results", "results"], ["/help", "Help"], ["/support", "Talk to us"], ["/legal", "Legal information"], ["/delete-account", "Delete your account"]]],
  ];
  return <footer className="on-navy mt-16 bg-navy text-white"><div aria-hidden="true" className="weave" /><div className="wrap py-10">
    <div className="grid grid-cols-2 gap-8 md:grid-cols-4">{groups.map(([h, links]) => <div key={h}><h2 className="text-[1rem] text-gold">{h}</h2><ul className="mt-2">{links.filter(([, , k]) => !k || features[k] || (!CONNECTED && ["minerals", "credit"].includes(k))).map(([href, l]) => <li key={href}><Link href={href} className="inline-block py-1.5 hover:underline">{l}</Link></li>)}{h === "Trust" && (f["footer.links"] ?? []).map((l: Row) => <li key={l.url}><a href={l.url} className="inline-block py-1.5 hover:underline">{l.title ?? l.label}</a></li>)}</ul></div>)}</div>
    <div className="mt-8 border-t border-white/25 pt-6"><Preferences lang={lang} low={low} /></div>
    <div className="mt-6 flex flex-wrap justify-between gap-x-10 gap-y-3 text-[.925rem] text-[#d5def0]">
      <div><p className="font-head font-semibold text-white">Afrivexis. Connecting Africa to Opportunity</p><p className="mt-1 max-w-xl">{f["company.legal_name"] ? `${f["company.legal_name"]}${f["company.registration_number"] ? `, registration number ${f["company.registration_number"]}` : ""}. ${f["company.address"] ?? ""}` : f["company.pending_note"]}</p></div>
      {!!f["footer.social"]?.length && <ul className="flex flex-wrap gap-4">{f["footer.social"].map((s: Row) => <li key={s.url}><Out href={s.url} className="underline">{s.title ?? s.label}</Out></li>)}</ul>}
      <p>Afrivexis shares information. It does not give legal, tax or investment advice.</p>
    </div>
  </div></footer>;
}
