import type { Row } from "./api";
import { count, day, daysLeft, money, moment } from "./format";
import { EVENT_KIND } from "./forms";
import { CARRIERS, CATEGORY, CONDITION, countryName, EXTRACTIVE_WORK, STORY, type Tone, TOPIC, UNIT, WORK_STAGE } from "./labels";
import { categoryLook, type Look } from "./looks";

/** What the website and the app say about a card in the news feed. The server decides what is in it, see services/api/app/feed.py. */
export const FEED_SHOW: Record<string, string> = { tenders: "Tenders", funding: "Money and support", jobs: "Paid work", trade: "Buyers and projects", offers: "Products and harvests", work: "Finished work", news: "News", events: "Events", learn: "Lessons" };
export const FEED_VIEW = { all: "Everything", for_you: "For you", following: "Following" };
export type FeedView = keyof typeof FEED_VIEW;
/** Which feature must be on before a choice above the feed makes sense. The others are always there. */
export const FEED_NEEDS: Record<string, string[]> = { offers: ["companies", "farming", "transport", "extractives"], work: ["showcases"], events: ["events"] };
export const feedShows = (features: Row) => Object.keys(FEED_SHOW).filter((k) => !FEED_NEEDS[k] || FEED_NEEDS[k].some((f) => features[f]));

const LOOKS: Record<string, { icon: string; look: Look }> = {
  story: { icon: "newspaper-outline", look: "navy" }, showcase: { icon: "construct-outline", look: "teal" }, produce: { icon: "leaf-outline", look: "green" }, product: { icon: "storefront-outline", look: "clay" }, transport: { icon: "truck-outline", look: "teal" },
  extractive: { icon: "diamond-outline", look: "clay" }, event: { icon: "calendar-outline", look: "blue" }, campaign: { icon: "cash-outline", look: "gold" }, lesson: { icon: "reader-outline", look: "green" }, headline: { icon: "globe-outline", look: "blue" },
};
export const feedLook = (c: Row) => c.kind === "opportunity" ? categoryLook(c.detail) : LOOKS[c.kind] ?? LOOKS.story;
/** Names one card, where the choice above the feed names many. */
const ONE: Record<string, string> = { procurement: "Tender", funding: "Funding", support_programme: "Training and support", trade: "Buyer looking", work: "Paid work", community_project: "Community project" };
export function feedLabel(c: Row): string {
  const d = c.detail as string;
  switch (c.kind) {
    case "opportunity": return ONE[d] ?? CATEGORY[d] ?? "Opportunity";
    case "story": return STORY[d as keyof typeof STORY] ?? "News";
    case "showcase": return WORK_STAGE[d as keyof typeof WORK_STAGE] ?? "Work";
    case "produce": return "From the farm";
    case "product": return "Product";
    case "transport": return CARRIERS[d as keyof typeof CARRIERS] ?? "Transport";
    case "extractive": return EXTRACTIVE_WORK[d as keyof typeof EXTRACTIVE_WORK] ?? "Mining, oil and gas";
    case "event": return EVENT_KIND[d as keyof typeof EVENT_KIND] ?? "Event";
    case "campaign": return "Free teaching";
    case "lesson": return "Lesson";
    default: return "News from outside";
  }
}
/** Everything that sells or is paid for says so. */
export const feedNotice = (c: Row): { text: string; tone: Tone } | null => c.sponsor ? { text: `Sponsored by ${c.sponsor}`, tone: "gold" } : c.kind === "opportunity" && c.status === "unverified_lead" ? { text: "Not checked yet", tone: "warn" } : c.sells ? { text: c.kind === "story" ? "Advertisement" : "For sale", tone: "gold" } : null;
export const feedPrice = (c: Row) => c.price_from ? `From ${money(c.price_from, c.currency)}${c.price_unit ? ` ${/^(each|per )/.test(c.price_unit) ? "" : "per "}${c.price_unit}` : ""}` : null;
/** Two to four short facts, the most useful first. */
export function feedFacts(c: Row, now = Date.now()): string[] {
  const left = c.kind === "opportunity" ? daysLeft(c.closes_at, now) : null, u = UNIT[c.unit as string];
  return [
    left?.text, c.kind === "opportunity" && (c.value_max ?? c.value_min) ? `Up to ${money(c.value_max ?? c.value_min, c.currency)}` : null,
    c.starts_at ? moment(c.starts_at, c.timezone) : null, c.quantity ? `${count(c.quantity)} ${u ? u[c.quantity === 1 ? 0 : 1] : c.unit ?? ""}`.trim() : null, c.sells ? feedPrice(c) : null, c.kind === "product" && c.detail !== "new" ? CONDITION[c.detail as keyof typeof CONDITION] : null,
    c.kind === "campaign" ? TOPIC[c.detail as keyof typeof TOPIC] : null, c.happened_on ? day(c.happened_on) : null, c.minutes ? `${c.minutes} min read` : null,
    [c.place, c.country_code && c.country_code !== c.place ? countryName(c.country_code) : null].filter(Boolean).join(", ") || null,
  ].filter((x): x is string => !!x);
}
/** Who posted it: a merchant, the buyer in an official notice, the newspaper, or our own team. */
export const feedFrom = (c: Row): string => c.merchant?.name ?? c.buyer ?? c.source ?? "Afrivexis";
export function ago(v?: string | null, now = Date.now()): string {
  if (!v) return "";
  const m = Math.floor((now - new Date(v).getTime()) / 60000);
  if (m < 1) return "Just now";
  if (m < 60) return `${m} min ago`;
  if (m < 1440) return `${Math.floor(m / 60)} h ago`;
  if (m < 2880) return "Yesterday";
  return m < 10080 ? `${Math.floor(m / 1440)} days ago` : day(v);
}
export const isOutside = (c: Row) => c.kind === "headline";
/** Opportunities keep their own list of saved things, because that list reminds people before something closes. */
export const feedSave = (c: Row): [path: string, method: string, body?: Row] => c.kind === "opportunity" ? [`/opportunities/${c.id}/save`, c.saved ? "DELETE" : "PUT", c.saved ? undefined : {}] : c.saved ? [`/feed/marks/saved/${c.kind}/${c.id}`, "DELETE"] : ["/feed/marks", "PUT", { kind: c.kind, item_id: c.id, mark: "saved" }];
/** The words and link for WhatsApp. News from outside keeps the address of whoever wrote it. */
export const feedShare = (c: Row, site: string) => `${c.title}\n${isOutside(c) ? c.link : site + c.link}`;
export const feedQuery = (p: { view?: string; show?: string; country?: string; cursor?: string | null; size?: number }) => ({ view: p.view === "all" ? undefined : p.view, show: p.show, country: p.country, cursor: p.cursor ?? undefined, size: p.size });
