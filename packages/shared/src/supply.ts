import type { Row } from "./index";

/** What somebody should know who wins a big job for the first time, here or anywhere else. General advice: the contract and the law of the country decide. */
export const FIRST_JOB = [
  { title: "Read the contract before you order", text: "Look for the start and end dates, who supplies what, what happens when you are late, and when you are paid." },
  { title: "Get the amounts from the plans", text: "Ask the client for the final drawings and the list of quantities. Your engineer or quantity surveyor works out how much you need. We never guess it." },
  { title: "Plan the money until the first payment", text: "Add up what you pay before the client pays you. Ask the client about an advance, suppliers about time to pay, and your bank about a loan or a guarantee." },
  { title: "Ask which papers must be ready", text: "This is often insurance, a guarantee, permits and a safety plan. It differs in each country, so ask the client in writing." },
  { title: "Compare at least three prices", text: "Check each company first. Never pay everything before the goods arrive, and be careful when bank details change." },
  { title: "Order in the order of the work", text: "A hired machine costs money while it stands still. Agree on delivery dates in writing." },
  { title: "Keep proof of everything", text: "Keep delivery notes, dated pictures and signed instructions. Agree on every change in writing before you do it." },
];
/** What somebody typed on the website waits on their own device while they open an account. */
export const JOB_WORDS = "afrivexis.job";
/** One line of a plan, as the person sees it before it is saved. */
export type PlanItem = { key: string; group: string; title: string; kind: string; unit: string | null; sector?: string; can_hire?: boolean; on: boolean; hire?: boolean; amount?: string };
export const planItems = (list: Row | undefined): PlanItem[] => (list?.items ?? []).map((i: Row) => ({ ...i, key: `${i.group}${i.title}`, on: true, amount: "" }) as PlanItem);
/** What is sent. Hiring a machine is a service, and an amount goes only with its unit. */
export const planBody = (items: PlanItem[]) => items.filter((i) => i.on && i.title.trim().length > 2).map((i) => { const n = Number(String(i.amount ?? "").replace(",", ".")), some = i.unit && n > 0; return { title: i.hire ? `${i.title} hire` : i.title.trim(), kind: i.hire ? "service" : i.kind, amount: some ? n : null, unit: some ? i.unit : null, sector: i.hire ? "hire" : i.sector ?? null }; });
type PlanCompany = { other: Row; near: string; same_town: boolean; connection: Row | null; best: boolean; matches: Row[] };
/** The companies of a plan, each once, with everything they can supply. The best match of each thing starts ticked. */
export function planCompanies(items: Row[]) {
  const by = new Map<string, PlanCompany>();
  for (const n of items) if (n.state === "open") n.matches.forEach((m: Row, i: number) => {
    const c: PlanCompany = by.get(m.other.id) ?? { other: m.other, near: m.near, same_town: m.same_town, connection: m.connection, best: false, matches: [] };
    c.matches.push(m); c.best ||= i === 0 && m.closeness === "close"; by.set(m.other.id, c);
  });
  return [...by.values()].sort((a, b) => b.matches.length - a.matches.length);
}
export const planMessage = (matches: Row[], place?: string | null) => `We are preparing a project${place ? ` in ${place}` : ""} and need: ${matches.map((m) => m.need.title + (m.need.amount ? ` (${m.need.amount} ${m.need.unit})` : "")).join(", ")}. Can you supply this, at what price and by when?`.slice(0, 2000);
