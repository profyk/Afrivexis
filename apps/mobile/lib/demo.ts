/**
 * Stands in for the backend and for sign-in, so people can try the app without accounts, a server or a connection.
 * The records in demo/data.json were read from the real backend, filled by services/api/scripts/demo.py.
 * Changes live in memory and are gone when the app restarts. Nothing leaves the phone.
 */
import { ApiError, type ApiOptions, type Row } from "@afrivexis/shared";
import file from "../demo/data.json";

const DEMO_LOGIN = { email: "owner@demo.test", password: "demo-only-password" };
export const demoLogin = () => state.wanted ? { ...DEMO_LOGIN, email: state.wanted.email } : DEMO_LOGIN;
type User = { name: string; email: string; fresh: boolean };
const DAY = 86400000, pages = file.pages as Record<string, Row>, owner = pages["/me"], newId = () => `demo-${Math.random().toString(36).slice(2)}`, now = () => new Date().toISOString();

/** Dates move along with the calendar, so the made-up notices never all close. */
const moved = Math.max(0, Math.floor((Date.now() - Date.parse(file.captured)) / DAY)) * DAY;
const fresh = <T,>(x: T): T => JSON.parse(JSON.stringify(x), (k, v) => typeof v === "string" && moved && /^(closes_at|starts_at|ends_at|created_at|last_used|last_message_at|last_checked_at|captured_at|valid_until|at|happened_on)$/.test(k) ? new Date(Date.parse(v) + moved).toISOString().slice(0, v.length === 10 ? 10 : undefined) : v);
const at = (path: string): Row => { const p = pages[path]; if (!p) throw new ApiError(404, "not_found", "This is not part of the test version."); return fresh(p); };

/** The made-up owner works in three ways: as a person, for a furniture maker, and for a fund. */
const WORKS = owner.organisations[0], FUND_ID = "demo-fund", PAGE_ID = "demo-fund-page";
const WORKING: Row[] = [{ ...WORKS, international: false, company_types: ["manufacturer"] }, { ...WORKS, id: FUND_ID, name: "Demo Growth Fund", buys: false, supplies: false, international: false, company_types: ["investor"] }];
const inDays = (n: number) => new Date(Date.now() + n * DAY).toISOString(), date = (n: number) => inDays(n).slice(0, 10);
const POSTS = (): Row[] => [
  { kind: "opportunity", detail: "work", title: "Demo: Upholstery learner", status: "verified_active", closes_at: inDays(19), answers: 5, waiting: 2, link: "/orgs/demo/listings/demo" }, { kind: "rfq", title: "Demo: 200 sheets of 16 mm board", status: "open", closes_at: inDays(13), answers: 3, waiting: 1, link: "/rfqs/demo-board" },
  { kind: "offering", detail: "product", title: "Demo: Double school desk", status: "published", answers: null, waiting: 0, link: "/orgs/demo/company" }, { kind: "showcase", title: "Demo: Library shelves", status: "draft", answers: null, waiting: 0, link: "/orgs/demo/showcases/demo" },
].map((p, i) => ({ id: `demo-post-${i}`, created_at: inDays(-3 * i - 2), closes_at: null, ...p }));
const ASKS = (): Row[] => [["Demo: 40 classroom tables", "Demo Learning Centre", 2], ["Demo: Office shelving", "Demo Clinic", 6]].map(([title, buyer, n], i) => ({ id: `demo-ask-${i}`, rfq_id: `demo-rfq-${i}`, ref: `DEMO-${i + 1}`, status: "invited", rfq_status: "open", title, buyer, closes_at: inDays(n as number) }));
const CASES = (): Row[] => [
  { id: "demo-case-1", title: "Demo: A second workshop to double our output", company: "Demo Joinery", stage: "growing", amount_min: 800000, amount_max: 1100000, figures_private: false, summary: "We turn orders away each month because our workshop is full.", use_of_funds: "A saw line, a spray booth and six months of rent.", progress: "We supply nine schools.", team: "Two owners and eleven staff.", risks: "Board prices move quickly, and two buyers make up most of our sales.", instruments: ["loan", "equity"], figures: { turnover_last_year: "R 3.1 million" }, fit: { fits: ["Sector", "Country", "Stage", "Amount"], does_not_fit: [] } },
  { id: "demo-case-2", title: "Demo: Cold rooms that run on sunlight", company: "Demo Solar Cold Rooms", stage: "trading", amount_min: null, amount_max: null, figures_private: true, summary: "Farmers lose fruit because the nearest cold room is hours away.", use_of_funds: "Twelve more cold rooms near farms.", progress: "Fourteen cold rooms are working.", team: "An engineer, a farmer and four technicians.", risks: "Repairs far from town cost more than planned.", instruments: ["equity"], fit: { fits: ["Sector", "Country", "Stage"], does_not_fit: [] } },
  { id: "demo-case-3", title: "Demo: Three more bakeries near taxi ranks", company: "Demo Bakery Group", stage: "growing", amount_min: 600000, amount_max: null, figures_private: false, summary: "Our two shops sell out before nine each morning.", use_of_funds: "Ovens and rent for three shops.", progress: "Two shops, both busy.", team: "One owner and nine staff.", risks: "Flour and power prices.", instruments: ["loan"], fit: { fits: ["Country", "Amount"], does_not_fit: ["Sector"] } },
].map((c) => ({ currency: "ZAR", country_code: "ZA", verification_level: 2, slug: "demo", page_published: false, sector_ids: [], checked_on: date(-15), check_expires_on: date(180), checks: { checked_on: date(-15), confirmed: ["Company registration", "Owners and their shares"] }, contact: null, ...c }));
const CONTACTS = (): Row[] => [
  { id: "demo-contact-1", company: "Demo Solar Cold Rooms", title: "Demo: Cold rooms that run on sunlight", message: "We have fourteen cold rooms working and farmers waiting. Could we show you one?", started_by: "business", status: "pending", created_at: inDays(-1) }, { id: "demo-contact-2", company: "Demo Bakery Group", title: "Demo: Three more bakeries near taxi ranks", message: "We want to open three more shops and would like to talk.", started_by: "business", status: "pending", created_at: inDays(-3) },
  { id: "demo-contact-3", company: "Demo Water Works", title: "Demo: Water meters for small towns", message: "Please tell us more about your plan.", started_by: "investor", status: "accepted", created_at: inDays(-50) },
].map((c) => ({ outcome: null, conversation_id: null, investor: "Demo Growth Fund", investor_slug: "demo-growth-fund", kind: "fund", ...c, ...state.contacts[c.id] }));
const investorPage = (): Row => ({ id: PAGE_ID, organisation_id: FUND_ID, name: "Demo Growth Fund", slug: "demo-growth-fund", kind: "fund", published: true, check_expires_on: date(180), new_facts: null, sector_ids: [], country_codes: ["ZA"], stages: ["trading", "growing"], instruments: ["equity", "loan"], amount_min: 500000, amount_max: 2000000, currency: "ZAR", check: { id: "demo-check", status: "passed", items: [] }, ...state.page });

const state = { contacts: {} as Record<string, Row>, page: {} as Row, user: null as User | null, wanted: null as User | null, saved: [] as string[], searches: [] as Row[], steps: {} as Record<string, Row>, lessons: [] as string[], follows: [] as string[], events: [] as string[], kept: [] as string[], hidden: [] as string[], topics: [] as string[], liked: {} as Record<string, number>, feedOff: false, read: [] as string[], sent: {} as Record<string, Row[]>, prefs: {} as Record<string, Row>, marketing: false, profile: {} as Row, sectors: null as string[] | null, deletion: null as Row | null, factor: null as { id: string; created_at: string; status: string } | null };
function reset() { Object.assign(state, { contacts: {}, page: {}, saved: [], searches: [], steps: {}, lessons: [], follows: [], events: [], kept: [], hidden: [], topics: [], liked: {}, feedOff: false, read: [], sent: {}, prefs: {}, marketing: false, profile: {}, sectors: null, deletion: null, factor: null }); }

const all = () => at("/opportunities?size=50").items as Row[], companies = () => at("/companies?size=50").items as Row[], meta = pages["/meta"];
const has = (q: string, ...texts: unknown[]) => q.toLowerCase().split(/\s+/).filter((w) => w.length > 1).every((w) => texts.join(" ").toLowerCase().includes(w));
const paged = (items: Row[], q: URLSearchParams) => { const size = Number(q.get("size") ?? 20), page = Number(q.get("page") ?? 1); return { items: items.slice((page - 1) * size, page * size), total: items.length, page, size }; };
const sector = (id: string | null) => meta.sectors.find((x: Row) => x.id === id)?.name;
const notes = () => state.user?.fresh ? [] : (at("/me/notifications").items as Row[]).map((n) => state.read.includes(n.id) ? { ...n, read_at: now() } : n);

function me(): Row {
  const u = state.user;
  if (!u) throw new ApiError(401, "sign_in", "Please sign in first.");
  const { display_name = u.name, sectors, ...profile } = state.profile;
  return { ...fresh(owner), display_name, email: u.email, profile: { ...owner.profile, ...profile }, sectors: sectors ?? owner.sectors, organisations: u.fresh ? [] : WORKING, unread: notes().filter((n) => !n.read_at).length, deletion: state.deletion };
}
function journey(): Row {
  const j = at("/impact/journey");
  j.steps = j.steps.map((x: Row) => ({ ...x, ...state.steps[x.id] }));
  return { ...j, completed: j.steps.filter((x: Row) => x.completed_at).length };
}
function conversation(id: string) { const c = at(`/conversations/${id}`); return { ...c, messages: [...c.messages, ...(state.sent[id] ?? [])] }; }

/** A few of the real topics (app.feed_topics), with a plain form of the real matching in services/feed. */
const TOPICS: Row[] = [
  { code: "tenders", area: "find", name: "Tenders", is: /^procurement$/ }, { code: "funding", area: "find", name: "Grants and funding", is: /^funding$|\b(grant|loan)s?\b/i }, { code: "training", area: "find", name: "Training and bursaries", is: /^support_programme$|\b(bursar|learnership|training)/i }, { code: "jobs", area: "find", name: "Jobs and paid work", is: /^work$|\b(vacanc|recruiting)/i },
  { code: "start", area: "learn", name: "Starting a business", is: /\b(start a|starting a|business plan|register)/i }, { code: "money", area: "learn", name: "Money skills", is: /\b(money|cash|saving|budget|debt)/i }, { code: "win_tenders", area: "learn", name: "How to win tenders", is: /\b(tender document|bid|read a tender|tax clearance)/i },
  { code: "youth", area: "care", name: "Chances for young people", is: /\b(youth|young)/i }, { code: "green", area: "care", name: "Clean energy and nature", is: /\b(solar|energy|recycling|climate)/i }, { code: "rural", area: "care", name: "Township and rural business", is: /\b(township|rural|village|farmer)/i },
];
const topicsOf = (c: Row) => TOPICS.filter((t) => t.is.test(c.detail ?? "") || t.is.test(`${c.title} ${c.text ?? ""}`));
const learned = (): Row[] => TOPICS.filter((t) => state.liked[t.code] > 1).map((t) => ({ tag: `t:${t.code}`, name: t.name, likes: true, strength: Math.min(3, state.liked[t.code] - 1) }));
/** Tenders, offers and lessons take turns, a plain form of the real mix in services/api/app/feed.py. */
function feed(q: URLSearchParams): Row {
  const SHOW: Record<string, string> = { procurement: "tenders", funding: "funding", support_programme: "funding", work: "jobs", trade: "trade", community_project: "trade", story: "news", headline: "news", showcase: "work", event: "events", lesson: "learn", campaign: "learn" };
  const listed: Row[] = all().filter((o) => o.status !== "closed").map((o, i) => ({ kind: "opportunity", id: o.id, detail: o.category, title: o.title, text: (o.excerpt ?? "").replace(/\s+/g, " "), link: `/opportunities/${o.id}`, at: new Date(Date.now() - (i * 7 + 2) * 3600000).toISOString(), country_code: o.country_code, place: o.location, closes_at: o.closes_at, status: o.status, buyer: o.buyer_name, value_max: o.value_max, currency: o.currency, saved: state.saved.includes(o.id) }));
  const lessons: Row[] = at("/content?kind=lesson").items.map((x: Row) => ({ kind: "lesson", id: x.id, detail: x.topic, title: x.title, text: x.summary, link: `/learn/${x.slug}`, minutes: x.minutes })), posts: Row[] = at("/feed").items, mixed: Row[] = [];
  for (let i = 0; i < Math.max(listed.length, posts.length, lessons.length); i++) mixed.push(...[posts[i], listed[i], lessons[i]].filter(Boolean));
  const view = q.get("view"), show = q.get("show"), country = q.get("country"), size = Number(q.get("size") ?? 12), from = Number(q.get("cursor") ?? 0);
  const items = mixed.map((c): Row => { const following = !!c.merchant && state.follows.includes(c.merchant.id); return { ...c, key: `${c.kind}:${c.id}`, saved: c.saved ?? state.kept.includes(c.id), merchant: c.merchant ? { ...c.merchant, following } : null, picture: null, more: 0, why: [...(following ? [`You follow ${c.merchant.name}`] : []), ...topicsOf(c).filter((t) => state.topics.includes(t.code)).map((t) => `You chose ${t.name}`), ...(state.feedOff ? [] : topicsOf(c).filter((t) => state.liked[t.code] > 1 && !state.topics.includes(t.code)).map((t) => `You often look at ${t.name}`))] }; })
    .filter((c) => !state.hidden.includes(c.id) && !state.hidden.includes(c.merchant?.id) && (!show || (SHOW[c.kind === "opportunity" ? c.detail : c.kind] ?? "offers") === show) && (!country || !c.country_code || c.country_code === country) && (view !== "following" || c.merchant?.following));
  // The posts that fit come first, but every fourth place stays for something different.
  if (view === "for_you" && !state.feedOff) { const fits = items.filter((c) => c.why.length), rest = items.filter((c) => !c.why.length); items.length = 0; while (fits.length || rest.length) items.push(...((items.length % 4 === 3 && rest.length) || !fits.length ? rest.splice(0, 1) : fits.splice(0, 1))); }
  return { items: items.slice(from, from + size), next: from + size < items.length ? String(from + size) : null, sponsor: null, you: state.user && { country_code: "ZA", sectors: true, topics: state.topics.length > 0, personalise: !state.feedOff, follows: state.follows.length } };
}

function read(path: string, q: URLSearchParams): unknown {
  const [, a, b, c] = path.split("/");
  if (path === "/me") return me();
  if (path === "/meta") { const m = at(path); return { ...m, features: { ...m.features, push: true, feed: true, feed_personal: true, investment: true } }; }
  if (path === "/opportunities") {
    const text = q.get("q") ?? "", s = sector(q.get("sector_id"));
    return paged(all().filter((o) => has(text, o.title, o.buyer_name, o.excerpt, o.location) && (!q.get("category") || o.category === q.get("category")) && (!s || o.sectors.includes(s)) && (!q.get("country") || o.country_code === q.get("country")) && (!q.get("region_id") || o.region_id === q.get("region_id")) && (!q.get("verified") || o.status === "verified_active")), q);
  }
  if (path === "/feed") return feed(q);
  if (path === "/feed/settings") return { available: true, personalise: !state.feedOff, country_code: "ZA", topics: TOPICS.map((t) => ({ ...t, chosen: state.topics.includes(t.code) })), sectors: me().sectors ?? [], learned: state.feedOff ? [] : learned() };
  if (path === "/feed/saved") return { items: feed(new URLSearchParams()).items.filter((c: Row) => c.kind !== "opportunity" && c.saved), gone: 0 };
  if (path === "/companies") {
    const s = sector(q.get("sector_id"));
    return paged(companies().filter((x) => has(q.get("q") ?? "", x.name, x.tagline, x.city, x.sectors) && (!s || x.sectors.includes(s)) && (!q.get("company_type") || x.company_types.includes(q.get("company_type")))), q);
  }
  if (a === "sectors") {
    // The test version holds made-up companies and notices only, so an industry shows those and no facts.
    const x = meta.sectors.find((y: Row) => y.code === b), ids = meta.sectors.filter((y: Row) => y.id === x?.id || y.parent_id === x?.id).map((y: Row) => y.name), mine = (y: Row) => y.sectors.some((n: string) => ids.includes(n)), money = (o: Row) => ["funding", "support_programme"].includes(o.category);
    if (!x) throw new ApiError(404, "not_found", "This is not part of the test version.");
    const work = all().filter(mine), few = new URLSearchParams("size=6");
    return { ...x, parts: meta.sectors.filter((y: Row) => y.parent_id === x.id), companies: paged(companies().filter(mine), few), opportunities: paged(work.filter((o) => !money(o)), few), funding: paged(work.filter(money), few), tools: [], needs: [], needed_by: [], facts: [] };
  }
  if (path === "/opportunities/saved") return all().filter((o) => state.saved.includes(o.id)).map((o) => ({ ...o, saved_id: o.id }));
  if (path === "/opportunities/searches") return state.searches;
  if (a === "organisations" && c === "posts") { const items = b === FUND_ID ? [{ id: PAGE_ID, kind: "investor_page", title: "Demo Growth Fund", status: "published", created_at: inDays(-90), closes_at: null, answers: 3, waiting: CONTACTS().filter((x) => x.status === "pending").length, link: "/portal/investors" }] : POSTS(); return { items, total: items.length, live: items.filter((p) => p.status !== "draft").length, waiting: items.reduce((n, p) => n + p.waiting, 0) }; }
  if (a === "organisations" && c === "followers") return { total: 31, new_this_week: 2 };
  if (a === "organisations" && c === "company") return { published: true, company_types: ["manufacturer"], completeness: { percent: 70 } };
  if (a === "organisations" && c === "quotations") return { invitations: b === FUND_ID ? [] : ASKS(), quotations: [] };
  if (path === "/investment/pages") return { pages: [investorPage()], risks: "Many new businesses fail, and you could lose everything you put in. Get your own legal and financial advice before you agree to anything." };
  if (a === "investment" && b === "pages") return CONTACTS();
  if (path === "/investment/cases") return { items: CASES().filter((x) => q.get("my_criteria") !== "true" || !x.fit.does_not_fit.length), risks: "Many new businesses fail, and you could lose everything you put in." };
  if (path === "/impact/journey") return journey();
  if (path === "/me/notifications") return paged(notes(), q);
  if (path === "/me/preferences") { const p = at(path); return { ...p, marketing: state.marketing, categories: p.categories.map((x: Row) => ({ push: true, ...x, ...state.prefs[x.category] })) }; }
  if (path === "/events") return paged(at(path).items.map((e: Row) => ({ ...e, registered: state.events.includes(e.id) })), q);
  if (path === "/content") return paged(at("/content?kind=lesson").items.map((x: Row) => ({ ...x, completed: state.lessons.includes(x.id) })), new URLSearchParams("size=50"));
  if (a === "content" && b === "lesson") { const x = at(path); return { ...x, completed: state.lessons.includes(x.id) }; }
  if (a === "companies") { const x = at(path); return { ...x, following: state.follows.includes(x.id) }; }
  if (path === "/conversations") return state.user?.fresh ? paged([], q) : paged(at(path).items.map((x: Row) => { const last = state.sent[x.id]?.at(-1); return last ? { ...x, unread: 0, last_message: last.body, last_mine: true, last_message_at: last.created_at } : x; }), q);
  if (a === "conversations" && !c) return conversation(b);
  return at(path === "/opportunities/matches" ? `${path}?org=${q.get("org")}` : path);
}

function write(method: string, path: string, body: Row): unknown {
  const [, a, b, c, d] = path.split("/"), on = method !== "DELETE", put = (list: string[], id: string) => { const i = list.indexOf(id); if (on && i < 0) list.push(id); if (!on && i >= 0) list.splice(i, 1); return { ok: true }; };
  const user = me();
  if (path === "/me") { Object.assign(state.profile, body); return me(); }
  if (path === "/me/delete") return state.deletion = { after: new Date(Date.now() + 30 * DAY).toISOString() };
  if (path === "/me/delete/cancel") { state.deletion = null; return { ok: true }; }
  if (path === "/me/notifications/read") { state.read.push(...(body.ids ?? notes().map((n) => n.id))); return { ok: true }; }
  if (path === "/me/preferences") { if ("marketing" in body) state.marketing = body.marketing; for (const x of body.categories ?? []) state.prefs[x.category] = x; return { ok: true }; }
  if (path === "/opportunities/searches") { const s = { ...body, id: newId() }; state.searches.push(s); return s; }
  if (a === "opportunities" && b === "searches") { state.searches = on ? state.searches.map((x) => x.id === c ? { ...x, ...body } : x) : state.searches.filter((x) => x.id !== c); return { ok: true }; }
  if (a === "opportunities" && c === "save") return put(state.saved, b);
  if (path === "/feed/settings") { if (body.topics) state.topics = body.topics; if (body.sectors) state.profile.sectors = body.sectors; if ("personalise" in body) { state.feedOff = !body.personalise; if (state.feedOff) state.liked = {}; } return { ok: true }; }
  if (path === "/feed/learned") { state.liked = {}; return { ok: true }; }
  if (path === "/feed/signals") { const c = feed(new URLSearchParams("size=500")).items.find((x: Row) => x.id === body.item_id); for (const t of c ? topicsOf(c) : []) state.liked[t.code] = (state.liked[t.code] ?? 0) + 1; return { ok: true }; }
  if (path === "/feed/marks") return put(body.mark === "saved" ? state.kept : state.hidden, body.item_id);
  if (a === "feed" && b === "marks") return put(c === "saved" ? state.kept : state.hidden, path.split("/")[5]);
  if (a === "companies" && c === "follow") return put(state.follows, b);
  if (a === "events" && c === "registration") return put(state.events, b);
  if (a === "content" && d === "done") return put(state.lessons, c);
  if (a === "impact" && b === "journey") {
    const x = journey().steps.find((s: Row) => s.id === c) as Row, finished = body.tasks_done.length === x.tasks.length;
    return state.steps[c] = { notes: body.notes ?? x.notes, tasks_done: body.tasks_done, completed_at: finished ? x.completed_at ?? now() : null };
  }
  if (a === "conversations" && c === "messages") { (state.sent[b] ??= []).push({ id: newId(), body: body.body, created_at: now(), warnings: [], sender: user.display_name, mine: true }); return { ok: true }; }
  if (path === "/assistant/ask") {
    const words = String(body.question).toLowerCase().match(/[a-z]{4,}/g) ?? [], score = (text: string) => words.filter((w) => text.toLowerCase().includes(w.replace(/s$/, ""))).length;
    const sources = [...all().map((o) => ({ title: o.title, path: `/opportunities/${o.id}`, n: score(`${o.title} ${o.excerpt} ${o.sectors}`) })), ...at("/content?kind=lesson").items.map((x: Row) => ({ title: x.title, path: `/learn/${x.slug}`, n: score(`${x.title} ${x.summary} ${x.topic}`) }))].filter((x) => x.n).sort((x, y) => y.n - x.n).slice(0, 5);
    return { id: newId(), parts: [], sources, message: sources.length ? "These records match your question. Open them to read more." : "Nothing published here matches your question yet." };
  }
  if (a === "investment" && b === "contacts" && c) { const was = state.contacts[c] ?? {}; state.contacts[c] = { ...was, ...(body.answer && { status: body.answer }), ...(body.outcome && { outcome: body.outcome }) }; return { ok: true, conversation_id: null }; }
  if (a === "investment" && d === "publish") { state.page = { published: body.published }; return { ok: true }; }
  if (path === "/me/push") return { id: "demo-phone", quiet: true };
  return { ok: true }; // reports, blocks and feedback have nothing to show afterwards
}

export async function demoApi(path: string, { method = "GET", body, signal }: ApiOptions = {}): Promise<unknown> {
  await new Promise((done) => setTimeout(done, 150));
  if (signal?.aborted) throw new Error("Stopped");
  const [p, q] = path.split("?");
  // Screens compare results by identity, so every answer is a new copy.
  return JSON.parse(JSON.stringify(method === "GET" ? read(p, new URLSearchParams(q)) : write(method, p, (body ?? {}) as Row)));
}

const listeners = new Set<(event: string, session: unknown) => void>(), session = () => state.user ? { access_token: "demo" } : null, tell = (event: string) => listeners.forEach((f) => f(event, session()));
const ok = (data: unknown = {}) => ({ data, error: null }), wrong = (message: string) => ({ data: null, error: { message } });
export const demoSupabase = {
  auth: {
    getSession: async () => ok({ session: session() }), refreshSession: async () => ok(),
    onAuthStateChange(f: (event: string, session: unknown) => void) { listeners.add(f); setTimeout(() => f("INITIAL_SESSION", session()), 0); return { data: { subscription: { unsubscribe: () => listeners.delete(f) } } }; },
    async signInWithPassword({ email }: { email: string }) {
      if (state.user) return ok(); // "confirm it is you"
      const w = state.wanted; reset();
      state.user = w && w.email.toLowerCase() === email.toLowerCase() ? w : { name: owner.display_name, email: DEMO_LOGIN.email, fresh: false };
      tell("SIGNED_IN"); return ok();
    },
    async signUp({ email, options }: { email: string; options: { data: Row } }) { state.wanted = { name: options.data.display_name, email, fresh: true }; return ok(); },
    async verifyOtp({ token }: { token: string }) { if (!/^\d{6}$/.test(token)) return wrong("code"); const w = state.wanted; reset(); state.user = w; tell("SIGNED_IN"); return ok(); },
    async resend() { return ok(); },
    async signOut() { state.user = null; tell("SIGNED_OUT"); return ok(); },
    startAutoRefresh() {}, stopAutoRefresh() {},
    mfa: {
      listFactors: async () => ok({ totp: state.factor ? [state.factor] : [], all: state.factor ? [state.factor] : [] }),
      getAuthenticatorAssuranceLevel: async () => ok({ currentLevel: "aal1", nextLevel: "aal1" }),
      enroll: async () => ok({ id: "demo-factor", totp: { secret: "DEMODEMODEMODEMO", uri: "otpauth://totp/Afrivexis:demo?secret=DEMODEMODEMODEMO&issuer=Afrivexis" } }),
      async challengeAndVerify({ code }: { code: string }) { if (!/^\d{6}$/.test(code)) return wrong("code"); state.factor ??= { id: "demo-factor", created_at: now(), status: "verified" }; return ok(); },
      async unenroll() { state.factor = null; return ok(); },
    },
  },
};

/** Says in the app why something did not open. */
let speak: (text: string) => void = () => {};
export const onDemoNote = (f: (text: string) => void) => { speak = f; };
export const demoNote = (text: string) => speak(text);
