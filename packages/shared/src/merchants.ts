import type { Row } from "./api";
import type { Look } from "./looks";

/** The categories a merchant account can have, as people meet them. Each one gathers the exact company types kept on the account, so nobody answers the same question twice. */
export const CATEGORIES: { key: string; label: string; icon: string; look: Look; line: string; types: string[] }[] = [
  { key: "maker", label: "Manufacturer", icon: "cog-outline", look: "navy", line: "Show what you make and answer buyers", types: ["manufacturer"] },
  { key: "farmer", label: "Farmer", icon: "leaf-outline", look: "green", line: "Sell crops, animals and farm food", types: ["producer", "cooperative"] },
  { key: "trader", label: "Shop or trader", icon: "storefront-outline", look: "clay", line: "Retail, wholesale, import and export", types: ["retailer", "wholesaler", "distributor", "importer", "exporter"] },
  { key: "transport", label: "Transport", icon: "truck-outline", look: "teal", line: "Road, rail, air and sea, customs and storage", types: ["logistics"] },
  { key: "mining", label: "Mining", icon: "layers-outline", look: "navy", line: "Minerals, services and equipment for mines", types: ["mining"] },
  { key: "oil_gas", label: "Oil and gas", icon: "flame-outline", look: "clay", line: "Fuel, gas, storage and services", types: ["oil_gas"] },
  { key: "builder", label: "Builder or contractor", icon: "hammer-outline", look: "gold", line: "Find work and hire a team", types: ["contractor"] },
  { key: "services", label: "Services", icon: "briefcase-outline", look: "blue", line: "Professionals, technology and advice", types: ["professional_services", "technology", "consultant"] },
  { key: "trainer", label: "Training and support", icon: "school-outline", look: "green", line: "Courses, coaching and programmes", types: ["training_provider", "support_organisation"] },
  { key: "investor", label: "Investor", icon: "trending-up-outline", look: "gold", line: "Write your page and meet businesses", types: ["investor"] },
];
export const categoriesOf = (o: Row) => CATEGORIES.filter((c) => c.types.some((t) => o.company_types?.includes(t)));
const institution = (o: Row) => o.kind === "institution";

type Kind = { key: string; title: string; text: string; icon: string; look: Look; to: (o: Row) => string; needs: string; feature?: string; when?: (o: Row) => boolean; best?: string[] };
const share = (o: Row, category: string) => `/orgs/${o.id}/listings/new?category=${category}`;
/** Everything a merchant can post. `best` lists the categories that see it first. */
const KINDS: Kind[] = [
  { key: "official", title: "Official notice", text: "It appears at once when we have confirmed your body, and links to your own website.", icon: "newspaper-outline", look: "navy", to: (o) => `/orgs/${o.id}/official`, needs: "opps.submit", feature: "official_publishers", when: (o) => o.institution_type === "government", best: ["institution"] },
  { key: "harvest", title: "Harvest or animals", text: "Say what is ready, how much and where. Crops show at once.", icon: "leaf-outline", look: "green", to: (o) => `/orgs/${o.id}/farming`, needs: "company.edit", feature: "farming", when: (o) => !o.international, best: ["farmer"] },
  { key: "product", title: "Product or service", text: "It shows on your public page, where buyers search.", icon: "pricetag-outline", look: "gold", to: (o) => o.international ? `/orgs/${o.id}/selling` : `/orgs/${o.id}/company#offerings`, needs: "company.edit", feature: "companies", best: ["maker", "farmer", "trader", "transport", "builder", "services", "trainer"] },
  { key: "transport", title: "Transport service", text: "Trucks, trains, aircraft, ships, forwarding, customs or storage. We check the papers the law asks for first.", icon: "truck-outline", look: "teal", to: (o) => `/orgs/${o.id}/transport`, needs: "company.edit", feature: "transport", when: (o) => !o.international, best: ["transport"] },
  { key: "extractives", title: "Mining, oil or gas", text: "Minerals, fuel, gas, equipment or services. We check your licence and the advert first.", icon: "layers-outline", look: "navy", to: (o) => `/orgs/${o.id}/extractives`, needs: "company.edit", feature: "extractives", when: (o) => !o.international, best: ["mining", "oil_gas"] },
  { key: "trade", title: "Trade offer", text: "Sell in bulk, look for supply, or find a distributor.", icon: "basket-outline", look: "clay", to: (o) => share(o, "trade"), needs: "opps.submit", best: ["maker", "farmer", "trader", "transport"] },
  { key: "work", title: "Job or learnership", text: "People can apply here, and you answer them here.", icon: "briefcase-outline", look: "blue", to: (o) => share(o, "work"), needs: "opps.submit", best: ["mining", "oil_gas", "builder", "services"] },
  { key: "rfq", title: "Request for prices", text: "Say what you need, and compare quotations side by side.", icon: "document-text-outline", look: "navy", to: (o) => `/orgs/${o.id}/rfqs/new`, needs: "rfq.manage", feature: "rfqs", when: (o) => o.buys, best: ["mining", "oil_gas", "maker", "trader", "builder"] },
  { key: "need", title: "Something you need", text: "We compare it with businesses in all of Africa and tell you who fits.", icon: "git-network-outline", look: "green", to: (o) => `/orgs/${o.id}/needs`, needs: "company.edit", feature: "business_matching", best: ["maker", "farmer", "trader", "transport", "mining", "oil_gas", "builder", "services"] },
  { key: "tender", title: "Tender or contract", text: "A formal request with a closing date and rules.", icon: "folder-open-outline", look: "navy", to: (o) => share(o, "procurement"), needs: "opps.submit", best: ["institution"] },
  { key: "funding", title: "Grant, bursary or loan", text: "Money that people or businesses can apply for.", icon: "cash-outline", look: "gold", to: (o) => share(o, "funding"), needs: "opps.submit", best: ["investor", "institution"] },
  { key: "support", title: "Training or support programme", text: "A course, incubator, mentor or market programme.", icon: "school-outline", look: "green", to: (o) => share(o, "support_programme"), needs: "opps.submit", best: ["trainer", "institution"] },
  { key: "tutorial", title: "Tutorial", text: "Teach what you know, in words, pictures or video.", icon: "play-circle-outline", look: "gold", to: (o) => `/orgs/${o.id}/stories/new?kind=tutorial`, needs: "company.edit", feature: "stories", when: (o) => !o.international, best: ["trainer", "services", "maker", "farmer"] },
  { key: "news", title: "News or update", text: "Share news from your trade, or tell people what is new.", icon: "newspaper-outline", look: "blue", to: (o) => `/orgs/${o.id}/stories/new?kind=update`, needs: "company.edit", feature: "stories", when: (o) => !o.international, best: ["institution"] },
  { key: "pictures", title: "Pictures and videos", text: "Show your work on your public page.", icon: "images-outline", look: "teal", to: (o) => `/orgs/${o.id}/company#media`, needs: "company.edit", feature: "media" },
  { key: "showcase", title: "Site or finished work", text: "Industrial sites, road construction, buildings and work you completed, in pictures.", icon: "business-outline", look: "clay", to: (o) => `/orgs/${o.id}/showcases/new`, needs: "company.edit", feature: "showcases", best: ["mining", "oil_gas", "builder", "maker", "trader", "transport", "farmer"] },
  { key: "event", title: "Event", text: "A workshop, webinar or trade day. You see who registers.", icon: "calendar-outline", look: "teal", to: (o) => `/orgs/${o.id}/events`, needs: "events.manage", feature: "events", best: ["trainer", "services"] },
  { key: "investor", title: "Investor page", text: "Say what you look for. We check the key facts first.", icon: "trending-up-outline", look: "green", to: (o) => `/portal/investors?org=${o.id}`, needs: "investment.manage", feature: "investor_directory", best: ["investor"] },
  { key: "case", title: "Business case for investors", text: "Say what money would do for your business.", icon: "rocket-outline", look: "clay", to: (o) => `/orgs/${o.id}/investment`, needs: "investment.manage", feature: "investment", when: (o) => !institution(o) },
  { key: "project", title: "Community project", text: "A public project that people or companies can join.", icon: "people-outline", look: "teal", to: (o) => share(o, "community_project"), needs: "opps.submit", best: ["institution"] },
  { key: "campaign", title: "Education campaign", text: "Lessons on money or business. Our team reviews it first.", icon: "bulb-outline", look: "gold", to: (o) => `/orgs/${o.id}/campaigns/new`, needs: "programme.manage", feature: "campaigns", when: institution, best: ["institution"] },
  { key: "programme", title: "Programme with groups", text: "Invite people and follow the progress they share.", icon: "git-network-outline", look: "blue", to: (o) => `/orgs/${o.id}/programmes`, needs: "programme.manage", feature: "programmes", when: institution, best: ["institution"] },
];
/** What this account may post, split into what fits its categories and the rest. */
export function postable(o: Row, features: Row) {
  const open = KINDS.filter((k) => o.permissions.includes(k.needs) && (!k.feature || features[k.feature]) && (!k.when || k.when(o)));
  const keys = [...categoriesOf(o).map((c) => c.key), ...(institution(o) ? ["institution"] : [])], fits = open.filter((k) => k.best?.some((b) => keys.includes(b)));
  return { fits, rest: open.filter((k) => !fits.includes(k)) };
}

/** How each posted thing is named in lists, and what an answer to it is called. */
export const POSTED: Record<string, { label: string; icon: string; look: Look; answer?: [string, string] }> = {
  opportunity: { label: "Opportunity", icon: "search-outline", look: "navy", answer: ["answer", "answers"] }, rfq: { label: "Request for prices", icon: "document-text-outline", look: "navy", answer: ["quotation", "quotations"] },
  event: { label: "Event", icon: "calendar-outline", look: "teal", answer: ["person registered", "people registered"] }, offering: { label: "Product or service", icon: "pricetag-outline", look: "gold" },
  produce: { label: "Harvest or animals", icon: "leaf-outline", look: "green" }, transport: { label: "Transport service", icon: "truck-outline", look: "teal" }, extractives: { label: "Mining, oil or gas", icon: "layers-outline", look: "navy" }, showcase: { label: "Site or finished work", icon: "business-outline", look: "clay" }, story: { label: "Tutorial or news", icon: "play-circle-outline", look: "gold" }, campaign: { label: "Campaign", icon: "bulb-outline", look: "gold" }, programme: { label: "Programme", icon: "git-network-outline", look: "blue" },
  investor_page: { label: "Investor page", icon: "trending-up-outline", look: "green", answer: ["contact", "contacts"] }, case: { label: "Business case", icon: "rocket-outline", look: "clay", answer: ["contact", "contacts"] },
};

/** The ways to look through everything an account has posted, the same in the portal and in the app. */
export const POST_FILTERS: [string, string, (p: Row) => boolean][] = [["all", "All", () => true], ["waiting", "Waiting for you", (p) => p.waiting > 0], ["live", "Live", (p) => ["verified_active", "unverified_lead", "open", "published", "live", "active"].includes(p.status)], ["review", "In review", (p) => ["under_review", "in_review"].includes(p.status)], ["draft", "Drafts and hidden", (p) => ["draft", "hidden"].includes(p.status)]];
