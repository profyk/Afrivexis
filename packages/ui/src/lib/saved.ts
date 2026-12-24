import "server-only";
import { AFRICA, ApiError, FEED_SHOW, type PageOf, type Row } from "@afrivexis/shared";
import listings from "../saved/listings.json";
import pages from "../saved/pages.json";

/** What the website shows while its backend is not online: the public answers of the real API, saved by services/api/scripts/saved_pages.py.
 * Lessons, legal texts, rules and figures are as they were on the last save. Open listings are counted, searched and closed here, so an old one never looks open. */
const { sources: SOURCES, ...ALL } = listings as unknown as Record<string, Row> & { sources: Row[] };
const LISTED = Object.values(ALL) as Row[], PAGES = pages as unknown as Record<string, Row>;
const SOURCE = Object.fromEntries((SOURCES as Row[]).map((s) => [s.id, s]));
const PARENT: Record<string, string | null> = Object.fromEntries(PAGES["/meta"].sectors.map((s: Row) => [s.id, s.parent_id]));
const NAME: Record<string, string> = Object.fromEntries(PAGES["/meta"].sectors.map((s: Row) => [s.id, s.name]));

const missing = () => new ApiError(404, "not_found", "We could not find that. It may have closed or moved.");
export const later = () => new ApiError(503, "not_online", "This part is not switched on yet. It opens together with accounts.");

// ---------- Open listings ----------
const over = (o: Row) => !!o.closes_at && Date.parse(o.closes_at) <= Date.now();
const full = (o: Row): Row => {
  const s = SOURCE[o.source_id] ?? {};
  return { requirements: [], awards: [], history: [], media: [], documents: [], sectors: [], warnings: [], for_groups: [], details: {}, description: o.title, source_name: s.name, attribution: s.attribution, licence_url: s.licence_url, known_gaps: s.known_gaps, ...o, ...(o.sectors && { sectors: o.sectors.map((s: Row) => ({ ...s, name: NAME[s.id] ?? s.name })) }), status: over(o) ? "closed" : o.status };
};
const card = (o: Row): Row => { const x = full(o); return { ...x, sectors: x.sectors.map((s: Row) => s.name), excerpt: x.description.slice(0, 280) }; };
/** The start of a word is enough, so "roads" finds "road" and "cleaning" finds "cleaners". */
const stems = (q: string) => (q.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []).filter((w) => w.length > 1 && !/^(the|and|for|of|in|to|a|an)$/.test(w)).map((w) => w.length > 4 ? w.replace(/(ies|ing|ers?|es|s)$/, "") : w);
const has = (text: string, words: string[]) => { const t = ` ${text.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ")}`; return words.every((w) => t.includes(` ${w}`)); };

function open(f: Record<string, string>): Row[] {
  const words = stems(f.q ?? ""), days = Number(f.closing_within);
  const hit = LISTED.filter((o) => (f.status === "all" || (f.status === "closed" ? over(o) : !over(o))) && (f.status !== "verified" || o.status === "verified_active")
    && (!f.category || o.category === f.category) && (!f.type || o.type === f.type) && (!f.country || o.country_code === f.country) && (!f.region_id || o.region_id === f.region_id) && (!f.procurement_class || o.procurement_class === f.procurement_class)
    && (!f.group || o.for_groups?.includes(f.group)) && (!f.pay || o.details?.pay === f.pay)
    && (!f.sector_id || o.sectors?.some((s: Row) => s.id === f.sector_id || PARENT[s.id] === f.sector_id))
    && (!days || (!!o.closes_at && Date.parse(o.closes_at) < Date.now() + days * 86_400_000))
    && (!f.q || o.source_reference === f.q.trim() || (!!words.length && has(`${o.title} ${o.description ?? ""} ${o.buyer_name} ${o.source_reference ?? ""}`, words))));
  const end = (o: Row) => o.closes_at ? Date.parse(o.closes_at) : Infinity, close = (a: Row, b: Row) => (end(a) === end(b) ? 0 : end(a) - end(b)) || a.id.localeCompare(b.id);
  if (f.sort === "newest" || f.status === "closed") return hit.sort((a, b) => (b.published_on ?? "").localeCompare(a.published_on ?? "") || a.id.localeCompare(b.id));
  if (f.sort === "relevance" && words.length) return hit.sort((a, b) => Number(has(b.title, words)) - Number(has(a.title, words)) || close(a, b));
  return hit.sort(close);
}
const money = (o: Row) => o.category === "funding" || o.category === "support_programme";
const count = (list: Row[], key: (o: Row) => string) => list.reduce<Record<string, number>>((n, o) => { n[key(o)] = (n[key(o)] ?? 0) + 1; return n; }, {});

// ---------- Lists and pages ----------
function page(items: Row[], f: Record<string, string>, usual = 20): PageOf {
  const size = Math.min(Math.max(Number(f.size) || usual, 1), 100), at = Math.max(Number(f.page) || 1, 1);
  return { items: items.slice((at - 1) * size, at * size), total: items.length, page: at, size };
}
/** The same answer as /trade/route: both countries must already trade under the agreement, and the first one that covers a country counts. */
function route(from: string, to: string): Row {
  const d = PAGES["/trade"], african = AFRICA.includes(from), trades = (a: Row, c: string) => a.members.some((m: Row) => m.country_code === c && m.status === "trading");
  const area = african && from !== to ? d.areas.find((a: Row) => trades(a, from) && trades(a, to)) : undefined;
  return { made_in: from, african, areas: area ? [{ ...area, countries: [to] }] : [], none: african && from !== to && !area ? [to] : [],
    rules: area ? d.rules.filter((r: Row) => (!r.area_code || r.area_code === area.code) && (!r.country_code || (r.audience !== "buyer" && r.country_code === from) || (r.audience !== "seller" && r.country_code === to))) : [] };
}

// ---------- The news feed ----------
const SHOWN: Record<string, string> = { procurement: "tenders", funding: "funding", support_programme: "funding", work: "jobs", trade: "trade", community_project: "trade" };
/** A plain form of services/api/app/feed.py: the newest listings and the lessons take turns, three to one. The place in it is two numbers and the day, because the lessons change places every day. */
function feed(f: Record<string, string>): Row {
  if (f.show && !Object.hasOwn(FEED_SHOW, f.show)) throw missing();
  const [day, a = 0, b = 0] = /^\d{4}-\d\d-\d\d\.\d{1,6}\.\d{1,6}$/.test(f.cursor ?? "") ? f.cursor.split(".").map((x, i) => i ? Number(x) : x) as [string, number, number] : [new Date().toISOString().slice(0, 10)], size = Math.min(Math.max(Number(f.size) || 20, 1), 40);
  const listed = open({ sort: "newest", country: f.country ?? "" }).filter((o) => !f.show || SHOWN[o.category] === f.show), all: Row[] = f.show && f.show !== "learn" ? [] : PAGES["/content?kind=lesson"].items.filter((x: Row) => x.access === "public"), turn = Math.floor(Date.parse(day) / 86_400_000) * 7;
  const lessons = all.map((_, i) => all[(i * 11 + turn) % all.length]).filter((x, i, l) => l.indexOf(x) === i), items: Row[] = [];
  let i = a, j = b;
  while (items.length < size && (i < listed.length || j < lessons.length)) {
    if (j < lessons.length && (i >= listed.length || items.length % 4 === 3)) { const x = lessons[j++]; items.push({ kind: "lesson", id: x.id, detail: x.topic, title: x.title, text: x.summary, link: `/learn/${x.slug}`, at: null, minutes: x.minutes }); }
    else { const o = card(listed[i++]); items.push({ kind: "opportunity", id: o.id, detail: o.category, type: o.type, title: o.title, text: o.excerpt === o.title ? "" : o.excerpt, link: `/opportunities/${o.id}`, at: o.published_on ? `${o.published_on}T06:00:00Z` : null, country_code: o.country_code, place: o.location, closes_at: o.closes_at, status: o.status, official: o.official, buyer: o.buyer_name, value_min: o.value_min, value_max: o.value_max, currency: o.currency }); }
  }
  return { items: items.map((x) => ({ key: `${x.kind}:${x.id}`, picture: null, merchant: null, why: [], saved: false, more: 0, ...x })), next: i < listed.length || j < lessons.length ? `${day}.${i}.${j}` : null, sponsor: null, you: null };
}

export function saved<T = Row>(asked: string): T {
  const url = new URL(asked, "http://saved"), path = decodeURIComponent(url.pathname), f = Object.fromEntries(url.searchParams);
  return structuredClone(find(path, f)) as T;
}
function find(path: string, f: Record<string, string>): unknown {
  if (path === "/opportunities") return { ...page(open(f), f), items: page(open(f), f).items.map(card) };
  if (path === "/feed") return feed(f);
  if (path === "/opportunities/stats") return { open: open({}).length, sources: SOURCES };
  const one = /^\/opportunities\/([\w-]+)$/.exec(path);
  if (one) { if (!Object.hasOwn(ALL, one[1])) throw missing(); return full(ALL[one[1]]); }
  if (path === "/trade/route") return route(f.made_in, f.to);

  // The saved answer whose own question fits best. What it was not asked is worked out below.
  const kept = Object.keys(PAGES).map((k) => { const [p, q] = k.split("?"); return { k, p, q: Object.fromEntries(new URLSearchParams(q)) }; })
    .filter((x) => x.p === path && Object.entries(x.q).every(([k, v]) => f[k] === v)).sort((a, b) => Object.keys(b.q).length - Object.keys(a.q).length)[0];
  if (!kept) {
    const list = path.slice(0, path.lastIndexOf("/"));
    throw list && Object.keys(PAGES).some((k) => k.split("?")[0] === list || k.startsWith(`${list}/`)) ? missing() : later();
  }
  const d = PAGES[kept.k];
  if (path.startsWith("/sectors/")) {
    const l = open({ sector_id: d.id, country: f.country ?? "" }), some = (list: Row[], size: number) => { const p = page(list, {}, size); return { ...p, items: p.items.map(card) }; };
    return { ...d, opportunities: some(l.filter((o) => !money(o)), 6), funding: some(l.filter(money), 4) };
  }
  if (path === "/gaps") return f.sector ? d.filter((g: Row) => g.sector_code === f.sector || g.industry_code === f.sector) : d;
  if (path.startsWith("/gaps/")) return { ...d, found: { ...d.found, tenders: open({ sector_id: d.sector_id, category: "procurement" }).length, funding: open({ category: "funding" }).length } };
  if (path.startsWith("/growth/countries/")) return { ...d, open_opportunities: Object.entries(count(open({ country: d.code }), (o) => o.category)).map(([category, n]) => ({ category, open: n })) };
  if (path === "/growth/sectors") return d.map((s: Row) => ({ ...s, open_opportunities: open({ sector_id: s.id, country: f.country ?? "" }).length }));
  if (!Array.isArray(d.items) && ["country", "country_code"].some((k) => f[k] && !kept.q[k])) throw missing(); // saved for another country
  if (f.version && d.version !== f.version) throw missing();
  if (!Array.isArray(d.items)) return d;
  const { q, page: at = "", size = "", ...rest } = f, words = stems(q ?? "");
  const items = d.items.filter((x: Row) => Object.entries(rest).every(([k, v]) => { const own = k in x ? x[k] : x[`${k}_code`]; return own === undefined || (Array.isArray(own) ? own.includes(v) : String(own) === v); })
    && (!words.length || has(`${x.title ?? x.name} ${x.summary ?? x.description ?? x.about ?? ""} ${PAGES[`${path}/${x.kind}/${x.slug}`]?.body ?? ""}`, words)));
  return { ...d, ...page(items, { page: at, size }, d.size) };
}
