import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { currencyOf, planBody, planCompanies, planItems, planMessage, accountsOf, ago, checkInDate, peopleWaiting, waitingFor, FEED_SHOW, feedFacts, feedLabel, feedNotice, feedSave, feedShare, feedShows, learnedText, pointsText, topicFields, topicsChosen, topicsFrom, topicWords, weightFields, weightsFrom, AFRICA, AFRICAN_COUNTRIES, findCountry, flagEmoji, homeOf, big, blocks, BUILT_IN, clean, daysLeft, device, en, LOOK, LOOK_DARK, missing, money, nextSteps, parseCsv, plural, salesNeeded, sides, translator, typed, type Field } from "../src";

describe("writing format", () => {
  it("keeps the text that follows a heading without an empty line", () => expect(blocks("## One\nFirst line\nsecond line\n\nNext")).toEqual([{ kind: "heading", text: "One" }, { kind: "text", text: "First line second line" }, { kind: "text", text: "Next" }]));
  it("reads lists, quotes and tables", () => expect(blocks("Do this:\n1. A\n   more\n2. B\n\n> Said\n\n| Name | Cost |\n|---|---|\n| Desk | R10 |").map((b) => b.kind)).toEqual(["text", "list", "quote", "table"]));
  it("loses no word of the lessons and legal documents that ship with the platform", () => {
    const words = (s: string) => s.replace(/<!--[\s\S]*?-->/g, "").replace(/^#{1,6}\s|^>\s?|^\s*[-*]\s|\|/gm, " ").split(/\s+/).filter((w) => /[\p{L}\p{N}]/u.test(w)).length;
    const root = join(__dirname, "../../../supabase/content"), files = readdirSync(root, { recursive: true }).map(String).filter((f) => f.endsWith(".md"));
    expect(files.length).toBeGreaterThan(0);
    for (const f of files) {
      const text = readFileSync(join(root, f), "utf8").replace(/^---\n[\s\S]*?\n---\n/, ""), shown = blocks(text).map((b) => b.kind === "list" ? b.items.map((x) => `${x.mark} ${x.text}`).join(" ") : b.kind === "table" ? [b.head, ...b.rows].flat().join(" ") : b.text).join(" ");
      expect([f, words(shown)]).toEqual([f, words(text)]);
    }
  });
});
describe("spreadsheets", () => {
  it("reads quotes, commas and Windows line ends", () => expect(parseCsv('a,b\r\n"x, y","say ""hi"""\r\n')).toEqual([{ a: "x, y", b: 'say "hi"' }]));
});
describe("words and numbers", () => {
  it("counts days to a closing time", () => { const now = Date.parse("2026-12-22T10:00:00Z"); expect(daysLeft("2026-12-21T10:00:00Z", now)?.past).toBe(true); expect(daysLeft("2026-12-24T10:00:00Z", now)?.soon).toBe(true); expect(daysLeft(null, now)).toBeNull(); });
  it("writes money and plurals", () => { expect(money(2500, "ZAR")).toMatch(/R\s?2.?500/); expect(plural(1, "bid")).toBe("1 bid"); expect(plural(3, "bid")).toBe("3 bids"); });
  it("names a device", () => { expect(device("Mozilla/5.0 (Linux; Android 14) Chrome/120 Mobile Safari/537.36")).toBe("Chrome on Android phone"); expect(device(null)).toBe("Unknown device"); });
});
describe("languages", () => {
  it.each(Object.keys(BUILT_IN))("%s uses known names only and falls back to English", (code) => { for (const k of Object.keys(BUILT_IN[code])) expect(en).toHaveProperty([k]); const t = translator(code); for (const k of Object.keys(en)) expect(t(k as keyof typeof en)).toBeTruthy(); });
  it("lets staff corrections win", () => expect(translator("zu", { "nav.home": "Fixed" })("nav.home")).toBe("Fixed"));
});
describe("forms", () => {
  const fields: Field[] = [{ name: "title", label: "Title", required: true }, { name: "value", label: "Value", kind: "number" }];
  it("asks for what is missing", () => { expect(missing(fields, {})).toHaveProperty("title"); expect(missing(fields, { title: "x" })).toEqual({}); });
  it("sends empty answers as nothing", () => expect(clean(fields, { title: "x", value: "" })).toEqual({ title: "x", value: null }));
});
describe("countries", () => {
  const all = AFRICAN_COUNTRIES(), first = (q: string) => findCountry(all, q)[0]?.value;
  it("knows all 55 member states by the names we use", () => { expect(new Set(AFRICA).size).toBe(55); expect(all.map((c) => c.label)).toEqual(expect.arrayContaining(["DR Congo", "Congo", "Cabo Verde", "Eswatini", "Sahrawi Republic", "Côte d’Ivoire"])); expect(all.every((c) => c.label !== c.value)).toBe(true); });
  it("has a flag for every one", () => { for (const c of AFRICA) expect(existsSync(new URL(`../../ui/public/brand/flags/${c}.svg`, import.meta.url)), c).toBe(true); expect(flagEmoji("KE")).toBe("🇰🇪"); });
  it.each([["ivory", "CI"], ["Cote d'Ivoire", "CI"], ["sao tome", "ST"], ["swaziland", "SZ"], ["drc", "CD"], ["niger", "NE"], ["nigeria", "NG"], ["congo", "CG"], ["guinea", "GN"], ["bissau", "GW"], ["south a", "ZA"]])("finds %s", (typed, code) => expect(first(typed)).toBe(code));
  it("finds nothing for nonsense, and everything for nothing", () => { expect(findCountry(all, "xyz")).toEqual([]); expect(findCountry(all, " ")).toHaveLength(55); });
  it("starts a merchant's forms at home, and those of a seller abroad with an open country", () => { const list = [{ code: "KE", currency: "KES" }]; expect(homeOf({ country_code: "KE" }, list)).toEqual({ country_code: "KE", currency: "KES" }); expect(homeOf({ country_code: "CN", international: true }, list)).toEqual({ country_code: undefined, currency: "USD" }); });
});
describe("next steps", () => {
  const now = Date.parse("2026-12-22T10:00:00Z"), org = { id: "o1", name: "Demo Works" }, me = { sectors: ["s"], organisations: [org], unread: 0 }, tender = { category: "procurement" };
  const plan = (done: number) => ({ completed: done, steps: [1, 2].map((position) => ({ position, title: `T${position}`, tasks_done: [], completed_at: position <= done ? "x" : null })) });
  it("puts a saved notice that closes soon before everything else, and leaves out closed ones", () => {
    const saved = [{ id: "late", title: "Late", closes_at: "2027-02-01T00:00:00Z" }, { id: "gone", title: "Gone", closes_at: "2026-12-21T00:00:00Z" }, { id: "soon", title: "Desks", closes_at: "2026-12-26T11:00:00Z" }];
    expect(nextSteps({ me, org, matches: [tender, tender, tender], saved, now }).map((s) => [s.title, s.to])).toEqual([["Closes in 4 days", "/opportunities/soon"], ["3 tenders match your business", "/orgs/o1/matches"]]);
  });
  it("says opportunity when matches are not all tenders, and never invents a match", () => {
    expect(nextSteps({ me, org, matches: [{ category: "trade" }] })[0].title).toBe("1 opportunity matches your business");
    expect(nextSteps({ me, org, matches: [] }).map((s) => s.key)).toEqual(["find"]);
  });
  it("helps a new person begin, and shows at most three", () => expect(nextSteps({ me: { sectors: [], organisations: [], unread: 2 }, journey: plan(0) }).map((s) => s.key)).toEqual(["interests", "business", "plan"]));
  it("carries on with a plan that has begun", () => expect(nextSteps({ me, journey: plan(1) })[0]).toMatchObject({ title: "Step 2: T2", text: "1 of 2 steps of your business plan finished." }));
  it("keeps every icon readable on its background (WCAG AA)", () => {
    const l = (h: string) => { const [r, g, b] = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((c) => c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
    for (const [ink, paper] of [...Object.values(LOOK), ...Object.values(LOOK_DARK)]) expect((Math.max(l(ink), l(paper)) + 0.05) / (Math.min(l(ink), l(paper)) + 0.05)).toBeGreaterThan(4.5);
  });
});

describe("gaps and sums", () => {
  it("says large numbers the way people do", () => expect([2_104_000_000, 984_900_000, 999_900_000, 2_500_000, 867_597, 4].map((n) => big(n).replace(/\s/g, " "))).toEqual(["2.1 billion", "985 million", "1 billion", "2.5 million", "868 000", "4"]));
  it("compares two figures only when they count the same thing in the same year", () => {
    const f = (side: string | null, year = 2025, unit = "usd") => ({ side, year, unit });
    expect(sides([f("buys"), f("sells"), f(null)])).toEqual({ pairs: [[f("buys"), f("sells")]], single: [f(null)] });
    expect(sides([f("buys"), f("sells", 2024)]).pairs).toEqual([]); expect(sides([f("raw"), f("made", 2025, "tonnes")]).pairs).toEqual([]); expect(sides([f("sells"), f("buys")]).pairs).toEqual([]);
  });
  it("reads amounts with a space, a comma or a point", () => expect(["1 200", "R1,200.50", "12,50", "1,200", "", "abc", "-5"].map(typed)).toEqual([1200, 1200.5, 12.5, 1200, 0, 0, 0]));
  it("works out the sales a month needs, and says when a price can never pay", () => {
    expect(salesNeeded({ price: 140, cost: 90, fixed: 3000, pay: 4000 })).toEqual({ left: 50, month: 140, day: 6 });
    expect(salesNeeded({ price: 90, cost: 90, fixed: 1, pay: 1 }).month).toBeNull(); expect(salesNeeded({ price: 80, cost: 90, fixed: 1, pay: 1 })).toMatchObject({ left: -10, month: null });
  });
});

describe("a feed for one person", () => {
  const topics = [{ code: "tenders", area: "find", name: "Tenders", chosen: true }, { code: "money", area: "learn", name: "Money skills", chosen: false }, { code: "green", area: "care", name: "Clean energy", chosen: true }];
  it("asks for topics in three questions and puts the answers together again", () => { expect(topicFields(topics).map((f) => f.name)).toEqual(["find", "learn", "care"]); expect(topicFields(topics.slice(0, 1))).toHaveLength(1); expect(topicsFrom(topicsChosen(topics))).toEqual(["tenders", "green"]); expect(topicsFrom({})).toEqual([]); });
  it("says what it learned in words", () => { expect(learnedText({ likes: true, strength: 2 })).toBe("You often look at this"); expect(learnedText({ likes: false, strength: 3 })).toBe("You hid posts like this"); });
  it("sends only the points that were filled in, and keeps a zero", () => { expect(weightsFrom(clean(weightFields(false), { topic: "40", explore: "0", fresh: "" }))).toEqual({ topic: 40, explore: 0 }); expect(pointsText([{ reason: "topic", name: "Tenders", points: 35 }, { reason: "different", points: 0 }, { reason: "country", points: 0 }])).toBe("Chosen topics (Tenders) 35, Something different"); });
  it("reads words from lines and commas, once each", () => expect(topicWords("Honey\nbeehive, honey\n\n")).toEqual(["honey", "beehive"]));
});
describe("the news feed", () => {
  const tender = { kind: "opportunity", id: "1", detail: "procurement", title: "Chairs", link: "/opportunities/1", closes_at: "2027-01-05T10:00:00Z", country_code: "ZA", place: "Tzaneen", status: "unverified_lead", saved: false }, news = { kind: "headline", id: "2", title: "New road", link: "https://example.org/road", source: "Example Daily" }, now = Date.parse("2027-01-01T10:00:00Z");
  it("says when something closes, sells or was not checked", () => {
    expect(feedFacts(tender, now)).toEqual(["4 days left", "Tzaneen, South Africa"]); expect(feedNotice(tender)?.text).toBe("Not checked yet");
    expect(feedFacts({ kind: "produce", quantity: 1, unit: "bag", sells: true, price_from: 12, currency: "ZAR", price_unit: "bag", country_code: "KE" }, now)).toEqual(["1 bag", expect.stringMatching(/^From R.12 per bag$/), "Kenya"]);
    expect(feedNotice({ kind: "story", sells: true })?.text).toBe("Advertisement"); expect(feedNotice({ kind: "campaign", sponsor: "Demo Bank" })?.text).toBe("Sponsored by Demo Bank"); expect(feedNotice(news)).toBeNull();
  });
  it("has a name for every kind", () => { for (const kind of ["opportunity", "story", "showcase", "produce", "product", "transport", "extractive", "event", "campaign", "lesson", "headline"]) expect(feedLabel({ kind }).length).toBeGreaterThan(3); });
  it("saves opportunities with their reminders, and the rest in the feed", () => { expect(feedSave(tender).slice(0, 2)).toEqual(["/opportunities/1/save", "PUT"]); expect(feedSave({ ...news, saved: true })).toEqual(["/feed/marks/saved/headline/2", "DELETE"]); });
  it("shares the address of whoever wrote the news", () => { expect(feedShare(news, "https://a.test")).toBe("New road\nhttps://example.org/road"); expect(feedShare(tender, "https://a.test")).toBe("Chairs\nhttps://a.test/opportunities/1"); });
  it("tells how old a post is", () => expect(["2027-01-01T09:59:50Z", "2027-01-01T09:15:00Z", "2027-01-01T04:00:00Z", "2026-12-31T04:00:00Z", "2026-12-28T04:00:00Z"].map((x) => ago(x, now))).toEqual(["Just now", "45 min ago", "6 h ago", "Yesterday", "4 days ago"]));
  it("offers only what is switched on", () => { expect(feedShows({})).not.toContain("offers"); expect(feedShows({ farming: true, showcases: true, events: true })).toEqual(Object.keys(FEED_SHOW)); });
});
describe("accounts in the app", () => {
  const me = { display_name: "Demo Person", organisations: [{ id: "a", name: "Demo Works", company_types: ["manufacturer"] }, { id: "b", name: "Demo Fund", company_types: ["investor"] }, { id: "c", name: "Demo Group", company_types: ["retailer", "investor"] }, { id: "d", name: "Demo New", company_types: null }] };
  it("gives each way of working its own account", () => expect(accountsOf(me).map((a) => a.key)).toEqual(["me", "merchant:a", "investor:b", "merchant:c", "investor:c", "merchant:d"]));
  it("puts what closes first at the top and leaves out what is over", () => {
    const now = Date.parse("2026-12-27T10:00:00Z"), ask = (id: string, closes_at: string, more = {}) => ({ id, rfq_id: id, title: id, buyer: "Demo Buyer", status: "invited", rfq_status: "open", closes_at, ...more });
    const list = waitingFor("a", [{ kind: "opportunity", id: "p", detail: "work", title: "Job", waiting: 2, link: "/x" }, { kind: "rfq", id: "q", title: "Board", waiting: 0, link: "/y" }], [ask("late", "2026-12-30T10:00:00Z"), ask("soon", "2026-12-28T10:00:00Z"), ask("over", "2026-12-26T10:00:00Z"), ask("done", "2026-12-29T10:00:00Z", { status: "quoted" })], now);
    expect(list.map((x) => x.key)).toEqual(["rfq:soon", "rfq:late", "opportunity:p"]);
    expect(peopleWaiting(list)).toBe(4);
    expect(waitingFor("a")).toEqual([]);
  });
  it("trusts an investor page only while its check is in date", () => { expect(checkInDate({ check_expires_on: "2026-12-27" }, "2026-12-27")).toBe(true); expect(checkInDate({ check_expires_on: "2026-12-26" }, "2026-12-27")).toBe(false); expect(checkInDate({})).toBe(false); });
});

describe("money of a country", () => {
  const all = [{ code: "NG", currency: "NGN" }, { code: "XX", currency: "XXX" }, { code: "ZA", currency: "ZAR" }];
  it("starts with the own currency, as text, and with dollars when we do not know it", () => expect(["NG", "ZA", "XX", "KE"].map((c) => currencyOf(all, c))).toEqual(["NGN", "ZAR", "USD", "USD"]));
});

describe("a project plan", () => {
  const items = planItems({ items: [{ group: "Machines", title: "Excavator", kind: "product", unit: "each", can_hire: true, sector: "machines" }, { group: "Materials", title: "Cement", kind: "product", unit: "tonne", sector: "building_materials" }] });
  it("sends only what is ticked, and hiring is a service", () => {
    expect(planBody([{ ...items[0], hire: true, amount: "2" }, { ...items[1], on: false }])).toEqual([{ title: "Excavator hire", kind: "service", amount: 2, unit: "each", sector: "hire" }]);
    expect(planBody([{ ...items[1], amount: "0,5" }])[0].amount).toBe(0.5);
    expect(planBody([items[1]])[0]).toMatchObject({ amount: null, unit: null });
  });
  it("shows each company once with everything it can supply", () => {
    const m = (id: string, other: string, title: string) => ({ id, other: { id: other, name: other }, near: "africa", same_town: false, connection: null, closeness: "close", need: { title }, offer: { name: title } });
    const c = planCompanies([{ state: "open", matches: [m("1", "a", "Cement"), m("2", "b", "Cement")] }, { state: "open", matches: [m("3", "b", "Sand")] }, { state: "met", matches: [m("4", "c", "Gravel")] }]);
    expect(c.map((x) => [x.other.id, x.matches.length])).toEqual([["b", 2], ["a", 1]]);
    expect(planMessage(c[0].matches, "Kano")).toBe("We are preparing a project in Kano and need: Cement, Sand. Can you supply this, at what price and by when?");
  });
});
