import type { Row } from "./api";
import { plural } from "./format";

/** One picture for each kind of thing, the same on the website and in the app. The names are Ionicons; the website keeps its copies in `public/brand/icons.svg`. */
export type Look = "navy" | "gold" | "green" | "clay" | "blue" | "teal";
export const LOOK: Record<Look, [ink: string, paper: string]> = { navy: ["#06225a", "#e1e9f7"], gold: ["#7a4b00", "#fbe8bd"], green: ["#0f6b46", "#d9f0e4"], clay: ["#8f3a17", "#fbe3d8"], blue: ["#0b4fb3", "#dbe8fb"], teal: ["#0b5c66", "#d6eef0"] };
export const LOOK_DARK: Record<Look, [ink: string, paper: string]> = { navy: ["#bcd0fb", "#223a70"], gold: ["#ffd47a", "#4a390f"], green: ["#8be3bb", "#14452f"], clay: ["#ffb598", "#54281a"], blue: ["#9cc4ff", "#173f80"], teal: ["#8fdfe8", "#124650"] };
export const CATEGORY_LOOK: Record<string, { icon: string; look: Look }> = {
  procurement: { icon: "document-text-outline", look: "navy" }, funding: { icon: "cash-outline", look: "gold" }, support_programme: { icon: "school-outline", look: "green" },
  trade: { icon: "basket-outline", look: "clay" }, work: { icon: "briefcase-outline", look: "blue" }, community_project: { icon: "people-outline", look: "teal" },
};
export const categoryLook = (c?: string | null) => CATEGORY_LOOK[c ?? ""] ?? { icon: "pricetag-outline", look: "navy" as Look };
export const CARRIER_LOOK: Record<string, { icon: string; look: Look }> = {
  road: { icon: "truck-outline", look: "teal" }, rail: { icon: "train-outline", look: "navy" }, air: { icon: "airplane-outline", look: "blue" }, sea: { icon: "boat-outline", look: "navy" }, forwarding: { icon: "globe-outline", look: "green" }, clearing: { icon: "clipboard-outline", look: "gold" },
  storage: { icon: "cube-outline", look: "clay" }, port: { icon: "boat-outline", look: "teal" }, airport: { icon: "airplane-outline", look: "gold" }, repair: { icon: "construct-outline", look: "clay" },
};
export const SECTOR_ICON: Record<string, string> = {
  agriculture: "leaf-outline", construction: "hammer-outline", manufacturing: "cog-outline", energy: "flash-outline", ict: "hardware-chip-outline", logistics: "cube-outline", health: "medkit-outline",
  education: "school-outline", professional: "briefcase-outline", mining: "diamond-outline", retail: "storefront-outline", tourism: "bed-outline", property: "business-outline", finance_services: "cash-outline",
  water: "water-outline", waste: "trash-bin-outline", fishing: "fish-outline", forestry: "flower-outline", vehicles: "car-outline", media: "color-palette-outline", personal: "cut-outline", oil_gas: "flame-outline", aviation: "airplane-outline", maritime: "boat-outline",
};
/** A part of an industry without a picture of its own takes the one of its parent. */
export const sectorIcon = (code?: string | null, parent?: string | null) => SECTOR_ICON[code ?? ""] ?? SECTOR_ICON[parent ?? ""] ?? "grid-outline";
/** Up to two letters that stand for a name where there is no picture. */
export const initials = (name?: string | null) => (name ?? "").replace(/^Demo:? /, "").split(/\s+/).filter((w) => /^[\p{L}\p{N}]/u.test(w)).slice(0, 2).map((w) => w[0].toUpperCase()).join("");

export type Step = { key: string; icon: string; look: Look; title: string; text: string; to: string };
type Known = { me: Row; org?: Row; matches?: Row[]; saved?: Row[]; journey?: Row; now?: number };
/** The organisation whose matches someone may see. */
export const matchOrg = (me?: Row | null): Row | undefined => me?.organisations.find((o: Row) => o.supplies && o.permissions.includes("opps.team"));
/** What someone can best do next, the most urgent first. It only repeats facts from their own records. `to` is a website path. */
export function nextSteps({ me, org, matches, saved, journey, now = Date.now() }: Known, most = 3): Step[] {
  const steps: Step[] = [], left = (o: Row) => (new Date(o.closes_at).getTime() - now) / 86400000;
  const soon = (saved ?? []).filter((o) => o.closes_at && left(o) > 0 && left(o) <= 7).sort((a, b) => left(a) - left(b))[0];
  if (soon) steps.push({ key: "closing", icon: "alarm-outline", look: "clay", title: left(soon) < 1 ? "Closes today or tomorrow" : `Closes in ${plural(Math.floor(left(soon)), "day")}`, text: `You saved “${soon.title}”.`, to: `/opportunities/${soon.id}` });
  if (org && matches?.length) {
    const tenders = matches.every((o) => o.category === "procurement"), n = matches.length;
    steps.push({ key: "matches", icon: "sparkles-outline", look: "gold", title: `${n >= 20 ? "20 or more" : n} ${tenders ? n === 1 ? "tender matches" : "tenders match" : n === 1 ? "opportunity matches" : "opportunities match"} your business`, text: `Picked from what ${org.name} does.`, to: `/orgs/${org.id}/matches` });
  }
  const next = journey?.steps.find((s: Row) => !s.completed_at);
  if (next && journey?.steps.some((s: Row) => s.completed_at || s.tasks_done?.length)) steps.push({ key: "plan", icon: "footsteps-outline", look: "green", title: `Step ${next.position}: ${next.title}`, text: `${journey.completed} of ${journey.steps.length} steps of your business plan finished.`, to: "/impact" });
  if (!me.sectors?.length) steps.push({ key: "interests", icon: "options-outline", look: "blue", title: "Tell us what interests you", text: "Choose your sectors, and we show what fits you first.", to: "/account/profile" });
  if (!me.organisations.length) steps.push({ key: "business", icon: "storefront-outline", look: "navy", title: "Add your business", text: "Get matches, answer buyers and prepare for tenders.", to: "/orgs/new" });
  if (next && !steps.some((s) => s.key === "plan")) steps.push({ key: "plan", icon: "footsteps-outline", look: "green", title: "Start your business plan", text: `${journey!.steps.length} short steps, at your own speed.`, to: "/impact" });
  if (me.unread) steps.push({ key: "news", icon: "notifications-outline", look: "teal", title: plural(me.unread, "new notification"), text: "See what changed since your last visit.", to: "/account/notifications" });
  if (!steps.length) steps.push({ key: "find", icon: "search-outline", look: "navy", title: "Find something new", text: "See everything that is open now.", to: "/opportunities" });
  return steps.slice(0, most);
}
