import type { Metadata } from "next";
import { LESSON_TOPIC, type Look, type PageOf } from "@afrivexis/shared";
import { Tile } from "@afrivexis/ui/icon";
import Link from "@afrivexis/ui/link";
import { LessonRow } from "@afrivexis/ui/lists";
import { maybe, meta, NONE, site } from "@afrivexis/ui/lib/server";
import { Prose } from "@afrivexis/ui/markdown";
import { FounderPhoto } from "@afrivexis/ui/founder";
import { Wall } from "@/components/wall";

export const metadata: Metadata = { title: "Shape your future", description: "Free lessons for young people on starting a career or a business, finding a mentor, character, and caring for body, mind and soul.", alternates: { canonical: "/future" } };
const PARTS: [topic: string, text: string, icon: string, look: Look][] = [["future", "Vision, small steps, mistakes and confidence.", "footsteps-outline", "gold"], ["career", "Choosing, finding and keeping work, and finding a mentor.", "briefcase-outline", "blue"], ["start", "From a complaint you hear to your first paying customers.", "bulb-outline", "clay"], ["character", "Honesty, saying no to bribes, and one good act a day.", "shield-checkmark-outline", "teal"], ["wellbeing", "Food, sleep, learning, faith and hard days.", "sunny-outline", "green"]];
export default async function Future() {
  const [{ fields: f }, l, m] = await Promise.all([site(), maybe<PageOf>("/content?kind=lesson&size=100", NONE), meta()]);
  const next: [string, string, string][] = [["/money", "Money skills", "Manage, borrow, save and invest with open eyes."], ["/opportunities?category=work", "Work and learnerships", "Earn while you learn."], ...(m.features.gaps ? [["/gaps", "Gaps to fill", "What we buy from far away and could make here."] as [string, string, string]] : []), ...(m.features.impact ? [["/impact/mentors", "Mentors", "Ask someone who has walked the road."] as [string, string, string]] : [])];
  return <>
    <Wall title={f["future.title"] || "Shape your future"} intro={f["future.tagline"]} />
    {!!l.items.length && <section className="wrap pt-12" aria-labelledby="lessons"><h2 id="lessons">Lessons to build with</h2><p className="mt-1 text-soft">Free and short. Each one ends with something you can do today.</p>
      <div className="mt-6 grid gap-6 md:grid-cols-2 xl:grid-cols-3">{PARTS.map(([topic, text, icon, look]) => { const items = l.items.filter((x) => x.topic === topic); return !!items.length && <section key={topic} className="card"><div className="flex items-center gap-4"><Tile big icon={icon} look={look} /><div><h3 className="text-[1.2rem]">{topic === "start" ? "Start a business" : LESSON_TOPIC[topic]}</h3><p className="text-soft">{text}</p></div></div><ul className="mt-3 -mx-3">{items.map((x) => <LessonRow key={x.id} l={x} />)}</ul></section>; })}
        <section className="on-navy flex flex-col rounded-[14px] bg-navy p-6 text-white"><h3 className="text-[1.2rem]">Then take the next step</h3><ul className="mt-4 space-y-4">{next.map(([href, t, d]) => <li key={href}><Link className="font-semibold text-gold underline underline-offset-4" href={href}>{t}</Link><p>{d}</p></li>)}</ul></section></div></section>}
    {f["future.support"] && <section className="wrap pt-10" aria-labelledby="support"><div className="rounded-[14px] bg-sun p-6 md:p-8"><h2 id="support">Is today too heavy?</h2><div className="mt-2"><Prose>{f["future.support"]}</Prose></div>{!!l.items.length && <p className="mt-4"><Link className="link font-semibold" href="/learn/when-life-is-heavy">What helps on a hard day</Link></p>}</div></section>}
    {f["future.letter"] && <section className="wrap grid gap-x-14 gap-y-8 pt-14 lg:grid-cols-[17rem_minmax(0,1fr)]" aria-labelledby="letter">
      <div className="lg:order-first">{f["founder.name"] && <div className="overflow-hidden rounded-[14px] bg-navy text-white max-lg:flex max-lg:items-end lg:sticky lg:top-24"><div className="max-lg:w-32 max-lg:shrink-0"><FounderPhoto name={f["founder.name"]} lazy /></div><div className="p-5"><p className="font-head text-[1.2rem] font-semibold">{f["founder.name"]}</p><p className="text-[#dbe4f5]">{f["founder.role"]}</p><p className="mt-2"><Link className="text-gold underline underline-offset-4" href="/about/founder">Read the full story</Link></p></div></div>}</div>
      <article><h2 id="letter" className="mb-5">A letter to young Africa</h2><Prose>{f["future.letter"]}</Prose>{f["founder.name"] && <p className="font-head mt-8 text-[1.2rem] font-semibold text-head">{f["founder.name"]}</p>}</article>
    </section>}</>;
}
