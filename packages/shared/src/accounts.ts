import type { Row } from "./api";
import { categoryLook, type Look } from "./looks";
import { POSTED } from "./merchants";

/** One sign-in can work in several ways: as a person, as a merchant and as an investor. Each has its own screens in the app. */
export type AccountKind = "personal" | "merchant" | "investor";
export type Account = { key: string; kind: AccountKind; name: string; line: string; org?: Row };
/** An organisation that invests and also trades appears twice, because the two need different screens. */
export function accountsOf(me: Row): Account[] {
  const list: Account[] = [{ key: "me", kind: "personal", name: me.display_name, line: "Personal: search, apply and learn" }];
  for (const org of me.organisations as Row[]) {
    const types: string[] = org.company_types ?? [], invests = types.includes("investor");
    if (!invests || types.length > 1) list.push({ key: `merchant:${org.id}`, kind: "merchant", name: org.name, line: "Merchant: sell, post and answer", org });
    if (invests) list.push({ key: `investor:${org.id}`, kind: "investor", name: org.name, line: "Investor: find and meet businesses", org });
  }
  return list;
}

export type Waiting = { key: string; icon: string; look: Look; title: string; text: string; to: string; people: number; closes_at?: string | null };
const time = (v?: string | null) => v ? new Date(v).getTime() : Infinity;
/** Everything that waits for a merchant's answer, what closes first at the top. It only repeats facts from the account's own records. */
export function waitingFor(org: string | undefined, posts?: Row[], invitations?: Row[], now = Date.now()): Waiting[] {
  const prices = (invitations ?? []).filter((i) => ["invited", "interested"].includes(i.status) && i.rfq_status === "open" && time(i.closes_at) > now)
    .map((i): Waiting => ({ key: `rfq:${i.id}`, icon: "document-text-outline", look: "navy", title: i.title, text: `${i.buyer} asks for your price`, to: `/rfqs/${i.rfq_id}?org=${org}`, people: 1, closes_at: i.closes_at }));
  const answers = (posts ?? []).filter((p) => p.waiting > 0).map((p): Waiting => {
    const { icon, look } = p.kind === "opportunity" ? categoryLook(p.detail) : POSTED[p.kind] ?? categoryLook();
    return { key: `${p.kind}:${p.id}`, icon, look, title: p.title, text: `${p.waiting} waiting for your answer`, to: p.link, people: p.waiting };
  });
  return [...prices.sort((a, b) => time(a.closes_at) - time(b.closes_at)), ...answers];
}
/** How many people wait. One post can have several. */
export const peopleWaiting = (list: Waiting[]) => list.reduce((n, w) => n + w.people, 0);
/** An investor page works with other people only while its check is in date. */
export const checkInDate = (row?: Row | null, today = new Date().toISOString().slice(0, 10)) => !!row?.check_expires_on && row.check_expires_on.slice(0, 10) >= today;
