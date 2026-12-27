"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { CATEGORIES, categoriesOf, categoryLook, CATEGORY, count, day, JOB_WORDS, ORG_KIND, plural, POST_FILTERS, postable, POSTED, type Look, type Row } from "@afrivexis/shared";
import Link from "@afrivexis/ui/link";
import { useApp, useLoad, View } from "@afrivexis/ui/client";
import { Icon, Tile } from "@afrivexis/ui/icon";
import { SignIn } from "@afrivexis/ui/auth";
import { InvestorPages } from "./org-invest";
import { Quilt } from "./quilt";
import { Badge, Empty, Note, PageHead, Status } from "@afrivexis/ui/ui";

/** The account someone works for. The choice is kept while the browser tab stays open. */
function useAccount() {
  const { me } = useApp(), router = useRouter(), asked = useSearchParams().get("org"), all: Row[] = me?.organisations ?? [];
  if (!me) return { all, account: undefined, pick: () => {} };
  let kept: string | null = null;
  try { if (asked && all.some((o) => o.id === asked)) sessionStorage.setItem("merchant", asked); kept = sessionStorage.getItem("merchant"); } catch { /* storage can be switched off */ }
  return { all, account: all.find((o) => o.id === (asked ?? kept)) ?? all[0], pick: (id: string) => router.push(`?org=${id}`) };
}
const Join = ({ next }: { next: string }) => <div className="flex flex-wrap gap-3"><Link className="btn btn-main" href={`/sign-up?next=${encodeURIComponent(next)}`}>Join free</Link><Link className="btn btn-line" href={`/sign-in?next=${encodeURIComponent(next)}`}>Sign in</Link></div>;
/** From the public page to the planner. The words are kept on this device, so nobody types them twice. */
export function ProjectDoor() {
  const { signedIn } = useApp(), { all, account } = useAccount(), router = useRouter(), job = useSearchParams().get("job"), mine = account?.international ? all.find((o) => !o.international) : account;
  useEffect(() => { try { if (job) localStorage.setItem(JOB_WORDS, job.slice(0, 500)); } catch { /* storage can be switched off */ } if (mine) router.replace(`/orgs/${mine.id}/supply`); }, [job, mine, router]);
  const { me } = useApp();
  if (mine || (signedIn !== false && !me)) return <Wait />;
  return <div className="wrap max-w-2xl py-12"><h1>Find the companies for your project</h1><p className="mt-3">Companies want to know who asks. Open a free account for your business, registered or not, or just for yourself. We keep what you typed.</p><div className="mt-6">{me ? <Link className="btn btn-main" href="/orgs/new">Open a merchant account</Link> : <Join next={`/portal/project${job ? `?job=${encodeURIComponent(job)}` : ""}`} />}</div></div>;
}
const Wait = () => <div className="wrap py-10"><div className="skeleton h-10 w-60" /><div className="skeleton mt-6 h-40" /></div>;

/** Pages that need an account. Without one, the page says how to get it. */
function Inside({ title, intro, path, children, action }: { title: string; intro: string; path: string; children: (o: Row) => ReactNode; action?: ReactNode }) {
  const { me, signedIn } = useApp(), { all, account, pick } = useAccount();
  if (signedIn !== false && !me) return <Wait />;
  return <div className="wrap py-8"><PageHead back={{ href: "/portal", label: "Merchant portal" }} title={title} intro={intro}>{action}{all.length > 1 && <Choose all={all} id={account!.id} pick={pick} />}</PageHead>
    {!me ? <Empty title="Sign in to go on"><div className="mt-3 flex justify-center"><Join next={path} /></div></Empty> : account ? <div key={account.id}>{children(account)}</div> : <Empty title="Open a merchant account first"><p>It is free, for a business or for yourself, and takes about two minutes.</p><Link className="btn btn-main mt-4" href="/orgs/new">Open a merchant account</Link></Empty>}</div>;
}
const Choose = ({ all, id, pick }: { all: Row[]; id: string; pick: (id: string) => void }) => <label className="flex items-center gap-2">Posting as<select className="field w-auto max-w-60" value={id} onChange={(e) => pick(e.target.value)}>{all.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</select></label>;

export function PortalHome() {
  const { me, signedIn } = useApp(), { all, account, pick } = useAccount();
  if (me && account) return <Dashboard key={account.id} o={account} choose={all.length > 1 && <Choose all={all} id={account.id} pick={pick} />} />;
  if (signedIn && !me) return <Wait />;
  return <Front joined={!!me} />;
}

const STEPS: [string, string, string][] = [["storefront-outline", "Open an account", "For a registered or informal business, an institution, or just yourself. Pick one or more categories."], ["rocket-outline", "Post", "Products, jobs, trade offers, requests for prices, events and more, all from one place."], ["people-outline", "Answer and follow up", "See who answered, what is waiting for you, and what came of it."]];
/** What a visitor sees: the way in, the kinds of merchant to start from, and how it works. */
function Front({ joined }: { joined: boolean }) {
  const { meta } = useApp(), to = (key: string) => joined ? `/orgs/new?as=${key}` : `/sign-up?next=${encodeURIComponent(`/orgs/new?as=${key}`)}`;
  return <><Quilt to={to}><div className="wrap"><h1>Sell, hire and get found</h1><p className="mt-3 text-[1.05rem] text-soft">Everyone who posts on Afrivexis has a merchant account, businesses and individuals alike. It is free to open.</p>
      <Link className="btn btn-gold mt-5 w-full" href={joined ? "/orgs/new" : `/sign-up?next=${encodeURIComponent("/orgs/new")}`}>Open a merchant account</Link>
      {!joined && <section className="mt-7 border-t border-line pt-6"><h2 className="mb-4 !text-[1.15rem]">Already have an account?</h2><SignIn join={false} /></section>}</div></Quilt>
    <div className="wrap pt-28"><h2>How it works</h2><ol className="mt-5 grid gap-x-10 gap-y-7 md:grid-cols-3">{STEPS.map(([icon, h, text]) => <li key={h} className="flex gap-4"><Tile icon={icon} look="navy" /><div><h3 className="text-[1.15rem]">{h}</h3><p className="mt-1 text-soft">{text}</p></div></li>)}</ol>
      <section className="mt-12 lg:hidden"><h2>Which one are you?</h2><p className="mt-1 text-soft">You can choose more than one, and change it later.</p>
        <ul className="mt-5 grid gap-3 sm:grid-cols-2">{CATEGORIES.map((c) => <li key={c.key} className="card card-link flex gap-4"><Tile icon={c.icon} look={c.look} /><div><Link className="cover font-head block font-semibold hover:underline" href={to(c.key)}>{c.label}</Link><p className="mt-0.5 text-[.95rem] text-soft">{c.line}</p></div></li>)}</ul></section>
      {!!meta.seller_countries?.length && <div className="mt-8"><Note title="Is your company outside Africa?">You can show products and machinery to African buyers after a company check. <Link className="link" href="/sell-to-africa">See how it works</Link></Note></div>}
      <div className="mt-8"><Note>Government body, bank, NGO or chamber? Choose “Institution” when you open the account. You can start at once, and your posts say “Institution not confirmed” until our team has checked. People who only search, save or learn do not need a merchant account.</Note></div></div></>;
}

type Card = { icon: string; look: Look; title: string; text: string; to: string; show?: unknown };
const Cards = ({ list }: { list: Card[] }) => <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{list.map((c) => <li key={c.title} className="card card-link flex gap-4"><Tile icon={c.icon} look={c.look} /><div><Link href={c.to} className="cover font-head block font-semibold leading-snug hover:underline">{c.title}</Link><p className="mt-1 text-[.95rem] text-soft">{c.text}</p></div></li>)}</ul>;

/** The merchant's own front page. Every number comes from the account's own records. */
function Dashboard({ o, choose }: { o: Row; choose: ReactNode }) {
  const { meta } = useApp(), f = meta.features, base = `/orgs/${o.id}`, can = (p: string) => o.permissions.includes(p), mine = categoriesOf(o), is = (k: string) => mine.some((c) => c.key === k), institution = o.kind === "institution";
  const posts = useLoad(`/organisations/${o.id}/posts`), page = useLoad(f.companies && can("company.edit") ? `/organisations/${o.id}/company` : null), sent = useLoad(f.rfqs && o.supplies && can("quote.read") ? `/organisations/${o.id}/quotations` : null);
  const fans = useLoad(f.feed && can("org.read") ? `/organisations/${o.id}/followers` : null);
  const invited = sent.data?.invitations.filter((i: Row) => ["invited", "sent", "pending", "viewed"].includes(i.status)).length ?? 0, any = !!posts.data?.total, c = page.data;
  const todo = c && posts.data && !o.international ? ([["Choose your categories", "So we can show you the right tools first", `${base}/company`, !!c.company_types.length || institution], ["Fill in your page", `${c.completeness.percent}% complete`, `${base}/company`, c.completeness.percent >= 60], ["Make your page public", "Buyers can then find you", `${base}/company`, c.published], ["Post something", "Your first product, job or offer", "/portal/post", any], ["Ask for a check", "A person confirms who you are, for free", `${base}/verification`, o.verification_level > 0 || institution]] as [string, string, string, boolean][]) : [];
  const left = todo.filter(([, , , done]) => !done), all: Card[] = [
    { icon: "globe-outline", look: "gold", title: "Sell to Africa", text: "Your check, your plan and your products", to: `${base}/selling`, show: o.international && f.international_sellers },
    { icon: "leaf-outline", look: "green", title: "Harvests and animals", text: "What you sell now, and who is buying", to: `${base}/farming`, show: f.farming && is("farmer") && !o.international },
    { icon: "document-text-outline", look: "navy", title: "Quotations we send", text: invited ? `${plural(invited, "buyer")} waiting for your price` : "Answer buyers who ask you for a price", to: `${base}/quotations`, show: f.rfqs && o.supplies && can("quote.read") },
    { icon: "sparkles-outline", look: "gold", title: "Matches", text: "Tenders and trade that fit your account", to: `${base}/matches`, show: o.supplies && can("opps.team") },
    { icon: "git-network-outline", look: "green", title: "Businesses that fit", text: "Who offers what you need, and who needs what you offer", to: `${base}/partners`, show: f.business_matching && can("network.request") },
    { icon: "search-outline", look: "clay", title: "Find suppliers", text: "Manufacturers, growers and wholesalers", to: is("trader") ? "/companies?company_type=manufacturer" : "/companies?role=supplies", show: f.companies && !o.international },
    { icon: "truck-outline", look: "teal", title: "Find a truck", text: "Carriers whose papers we confirmed", to: "/transport", show: f.transport && is("farmer") },
    { icon: "trending-up-outline", look: "green", title: "Investor page", text: "Your page, its check and who wrote to you", to: `/portal/investors?org=${o.id}`, show: f.investor_directory && is("investor") && can("investment.manage") },
    { icon: "business-outline", look: "blue", title: "Public page", text: c ? `${c.completeness.percent}% complete, ${c.published ? "public" : "not public yet"}` : "What buyers read about you", to: `${base}/company`, show: f.companies && can("company.edit") },
    { icon: "shield-checkmark-outline", look: "green", title: "Verification", text: o.verification_level ? `Level ${o.verification_level}` : "Not verified yet", to: `${base}/verification`, show: f.companies },
    { icon: "checkmark-circle-outline", look: "teal", title: "Results", text: "Record sales, contracts and jobs", to: `${base}/results`, show: f.results && !o.international },
  ];
  const cards = all.filter((x) => x.show);
  return <div className="wrap py-8"><PageHead title={o.name} intro={<span className="flex flex-wrap items-center gap-2">{ORG_KIND[o.kind as keyof typeof ORG_KIND]}{mine.map((x) => <Badge key={x.key} tone="info">{x.label}</Badge>)}{o.international && <Badge tone="info">International seller</Badge>}{o.institution_status === "pending" && <Badge tone="warn">Institution not confirmed</Badge>}</span>}>{choose}<Link className="btn btn-main" href="/portal/post">Post something</Link></PageHead>
    <ul className={`grid gap-3 ${fans.data ? "grid-cols-2 lg:grid-cols-4" : "sm:grid-cols-3"}`}>{[["Live posts", posts.data?.live], ["Waiting for your answer", posts.data?.waiting], ["All posts", posts.data?.total]].map(([l, n]) => <li key={String(l)} className="card"><Link href="/portal/posts" className="block"><span className="font-head block text-[1.8rem] font-semibold tabular-nums text-head">{n ?? "…"}</span><span className="text-soft">{l}</span></Link></li>)}{fans.data && <li className="card"><span className="font-head block text-[1.8rem] font-semibold tabular-nums text-head">{count(fans.data.total)}</span><span className="text-soft">{fans.data.total === 1 ? "Follower" : "Followers"}{!!fans.data.new_this_week && `, ${count(fans.data.new_this_week)} new this week`}</span></li>}</ul>
    {f.feed && <p className="mt-3 text-soft">What you post is also in the <Link className="link" href="/feed">news feed</Link>, and followers hear about it once a day at most.</p>}
    {!!left.length && <section className="mt-10"><h2>Get ready to sell</h2><p className="mt-1 text-soft">{todo.length - left.length} of {todo.length} done</p><progress className="mt-2 h-2.5 w-full max-w-md accent-tick" max={todo.length} value={todo.length - left.length} aria-label="Steps done" /><ul className="rows mt-2">{todo.map(([h, text, to, done]) => <li key={h} className="flex items-center gap-3 py-3"><Icon name={done ? "checkmark-circle-outline" : "arrow-forward-outline"} className={`size-6 ${done ? "text-good" : "text-soft"}`} />{done ? <span className="text-soft">{h}<span className="sr-only">, done</span></span> : <span><Link className="font-semibold hover:underline" href={to}>{h}</Link><span className="block text-soft">{text}</span></span>}</li>)}</ul></section>}
    <section className="mt-10"><div className="mb-3 flex flex-wrap items-center justify-between gap-3"><h2>Latest posts</h2>{any && <Link className="link" href="/portal/posts">See all</Link>}</div><View from={posts}>{(d) => d.items.length ? <Posts list={d.items.slice(0, 5)} /> : <Empty title="Nothing posted yet"><Link className="btn btn-main mt-3" href="/portal/post">Post something</Link></Empty>}</View></section>
    <section className="mt-10"><div className="mb-3 flex flex-wrap items-center justify-between gap-3"><h2>Your tools</h2><Link className="link" href={base}>All tools, team and settings</Link></div><Cards list={cards} /></section></div>;
}

export const PostSomething = () => <Inside title="Post something" intro="Choose what you want to share. Posting is free. Never ask people to pay to apply." path="/portal/post">{(o) => <Kinds o={o} />}</Inside>;
function Kinds({ o }: { o: Row }) {
  const { meta } = useApp(), { fits, rest } = postable(o, meta.features), show = (l: typeof fits) => <Cards list={l.map((k) => ({ icon: k.icon, look: k.look, title: k.title, text: k.text, to: k.to(o) }))} />;
  if (!fits.length && !rest.length) return <Empty title="Your role does not include posting"><p>Ask an Owner of {o.name} to change your role.</p></Empty>;
  return <>{!!fits.length && <section><h2 className="mb-3">Fits your account</h2>{show(fits)}</section>}{!!rest.length && <section className={fits.length ? "mt-10" : ""}><h2 className="mb-3">{fits.length ? "You can also post" : "What do you want to post?"}</h2>{show(rest)}</section>}
    {!o.buys && !o.international && <p className="mt-6 text-soft">Do you want to ask suppliers for prices too? <Link className="link" href={`/orgs/${o.id}/settings`}>Turn on “We buy from suppliers”</Link></p>}</>;
}

const Posts = ({ list }: { list: Row[] }) => <ul className="rows">{list.map((p) => { const k = POSTED[p.kind], look = p.kind === "opportunity" ? categoryLook(p.detail) : k; return <li key={p.kind + p.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-4"><Tile icon={look.icon} look={look.look} /><div className="min-w-0 flex-1 basis-56"><Link className="font-semibold hover:underline" href={p.link}>{p.title}</Link><p className="text-soft">{[p.kind === "opportunity" ? CATEGORY[p.detail] : k.label, `added ${day(p.created_at)}`].join(", ")}</p></div><div className="flex flex-wrap items-center gap-2">{!!p.waiting && <Badge tone="warn">{p.waiting} waiting for you</Badge>}{p.answers !== null && k.answer && <span className="text-soft">{plural(p.answers, ...k.answer)}</span>}<Status value={p.status} /></div></li>; })}</ul>;
export const MyPosts = () => <Inside title="My posts" intro="Everything this account has posted, and who answered." path="/portal/posts" action={<Link className="btn btn-main" href="/portal/post">Post something</Link>}>{(o) => <PostList id={o.id} />}</Inside>;
function PostList({ id }: { id: string }) {
  const l = useLoad(`/organisations/${id}/posts`), [show, set] = useState("all"), pick = POST_FILTERS.find(([k]) => k === show)![2];
  return <View from={l}>{(d) => !d.items.length ? <Empty title="Nothing posted yet"><Link className="btn btn-main mt-3" href="/portal/post">Post something</Link></Empty> : <><div role="group" aria-label="Show" className="mb-4 flex flex-wrap gap-2">{POST_FILTERS.map(([k, label, f]) => <button key={k} type="button" aria-pressed={show === k} className="btn btn-line btn-small aria-pressed:bg-navy aria-pressed:text-white" onClick={() => set(k)}>{label} ({d.items.filter(f).length})</button>)}</div>{d.items.some(pick) ? <Posts list={d.items.filter(pick)} /> : <p className="text-soft">None now.</p>}</>}</View>;
}

export const InvestorDesk = () => <Inside title="Your investor page" intro="You write and publish it. Everyday details change at once. Key facts are checked first." path="/portal/investors">{(o) => <Investor o={o} />}</Inside>;
function Investor({ o }: { o: Row }) {
  const { me, meta } = useApp();
  if (!meta.features.investor_directory) return <Empty title="Investor pages are not open yet" />;
  return <InvestorPages start={o.id} orgs={me!.organisations.filter((x: Row) => x.permissions.includes("investment.manage"))} />;
}
