import type { Row } from "./api";
import { count, day, daysLeft, money, moment } from "./format";
import { EVENT_KIND, type Field } from "./forms";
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

// ---------- A feed for one person ----------
/** What someone can choose, in three questions. The topics themselves come from the server, because our team can add more. */
export const FEED_AREA: Record<string, [label: string, help: string]> = { find: ["What do you want to find?", "New posts about these come first."], learn: ["What do you want to learn about?", "Lessons, news and tutorials."], care: ["What do you care about?", ""] };
export const topicFields = (topics: Row[]): Field[] => Object.entries(FEED_AREA).map(([area, [label, help]]): Field => ({ name: area, label, help: help || undefined, kind: "many", options: topics.filter((t) => t.area === area).map((t) => ({ value: t.code, label: t.name })) })).filter((f) => f.options?.length);
export const topicsChosen = (topics: Row[]): Row => Object.fromEntries(Object.keys(FEED_AREA).map((a) => [a, topics.filter((t) => t.area === a && t.chosen).map((t) => t.code)]));
export const topicsFrom = (v: Row): string[] => Object.keys(FEED_AREA).flatMap((a) => v[a] ?? []);
export const FEED_LEARNED = { 1: "You looked at this once or twice", 2: "You often look at this", 3: "You look at this very often" };
/** What the feed learned, as a sentence that someone can agree or disagree with. */
export const learnedText = (x: Row): string => x.likes ? FEED_LEARNED[x.strength as 1 | 2 | 3] : "You hid posts like this";
export const FEED_PROMISES = ["Nobody can pay for a higher place. Adverts say that they are adverts.", "It never learns from posts about health, belief or where someone comes from.", "The topics you choose always count more than what it learned.", "Some posts are different on purpose, so that you don’t miss a chance.", "Other people and merchants never see what you open or save."];
/** Tells the server that someone opened or shared a post. It never stops the person: when it fails, nothing happens. */
export const feedSignal = (c: Row, what: "opened" | "shared"): [path: string, body: Row] => ["/feed/signals", { kind: c.kind, item_id: c.id, what }];
export const WHY_NEW = "It is new. Without your own choices, the newest posts come first.";

// ---------- For our team: how the feed chooses ----------
export const FEED_WEIGHT: Record<string, [label: string, help: string]> = {
  topic: ["Chosen topics", "The post is about a topic the person chose."], follow: ["Followed merchants", "The person follows the merchant."], fresh: ["New posts", "Full points on the first day, then fewer each day."], industry: ["Industries", "The post is in an industry the person chose."],
  learned: ["Learned from use", "Like posts the person opened, saved or shared."], country: ["Same country", "The post is for the person’s country."], region: ["Same province or region", "The post is close to the person."], crowd: ["People like them", "Saved by at least five people with the same region or industry."],
  closing: ["Closing soon", "The closing date is near, but there is still time to act."], variety: ["Variety", "Points taken off when posts of the same kind or merchant follow each other."], explore: ["Something different", "Every how many posts something outside the usual choice comes. 0 switches it off."],
};
/** Why a post got its points, for our team. */
export const pointsText = (parts: Row[]): string => parts.filter((p) => p.points || p.reason === "different").map((p) => `${{ different: "Something different", label: "What they told us about themselves", reaches: "Also for their country" }[p.reason as string] ?? FEED_WEIGHT[p.reason]?.[0] ?? p.reason}${p.name ? ` (${p.name})` : ""}${p.points ? ` ${p.points}` : ""}`).join(", ");
export const weightFields = (all: boolean): Field[] => Object.entries(FEED_WEIGHT).map(([name, [label, help]]) => ({ name, label, help, kind: "number", required: all }));
/** Only the numbers that were filled in. A country keeps the general number for the rest. */
export const weightsFrom = (v: Row): Record<string, number> => Object.fromEntries(Object.keys(FEED_WEIGHT).filter((k) => v[k] !== undefined && v[k] !== null && v[k] !== "").map((k) => [k, Number(v[k])]));
export const topicWords = (text: string): string[] => [...new Set((text ?? "").split(/[\n,]/).map((x) => x.trim().toLowerCase()).filter(Boolean))];
