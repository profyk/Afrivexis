import type { CSSProperties, ReactNode } from "react";
import type { Look } from "@afrivexis/shared";
import { Icon } from "@afrivexis/ui/icon";
import Link from "@afrivexis/ui/link";
import { Woven } from "@afrivexis/ui/woven";
import { CATEGORIES } from "@/lib/merchants";

const PAPER: Record<Look, string> = { navy: "#06225a", blue: "#0b4fb3", green: "#0f6b46", clay: "#8f3a17", teal: "#0b5c66", gold: "#e0a11b" };
/** Rows arrive from the side and the others from above, the way a cloth is woven. */
const lay = (i: number, across: number) => ({ "--at": `${(i % across + Math.floor(i / across)) * 70}ms`, "--from": Math.floor(i / across) % 2 ? "0 -40%" : "-40% 0" }) as CSSProperties;

/** The cloth: a patch for each kind of merchant between woven ones. With `to`, each kind is a link. */
const Cloth = ({ to }: { to?: (key: string) => string }) => <ul className="grid h-full grid-cols-4 grid-rows-5">{Array.from({ length: CATEGORIES.length * 2 }, (_, i) => {
  if ((i + Math.floor(i / 4)) % 2) return <li key={i} aria-hidden="true" className="patch" style={lay(i, 4)}><Woven n={i >> 1} /></li>;
  const c = CATEGORIES[i >> 1], ink = c.look === "gold" ? "text-on-gold" : "text-white";
  const inside = <><Icon name={c.icon} className="size-9 xl:size-11" /><span className="font-head font-semibold leading-tight xl:text-[1.1rem]">{c.label}</span></>, look = `flex size-full flex-col justify-between p-3.5 xl:p-5 ${ink}`;
  return <li key={i} className="patch" style={{ ...lay(i, 4), background: PAPER[c.look] }}>{to ? <Link href={to(c.key)} className={`patch-link ${look}`}>{inside}</Link> : <div className={look}>{inside}</div>}</li>;
})}</ul>;
/** One row of the same cloth for phones and small tablets. */
const Strip = () => <div aria-hidden="true" className="grid grid-cols-4 sm:grid-cols-8 lg:hidden">{Array.from({ length: 8 }, (_, i) => { const c = CATEGORIES[i]; return <div key={i} className={`patch aspect-square ${i > 3 ? "max-sm:hidden" : ""}`} style={{ ...lay(i, 8), background: PAPER[c.look] }}>{i % 2 ? <Woven n={i} /> : <span className={`flex size-full items-center justify-center ${c.look === "gold" ? "text-on-gold" : "text-white"}`}><Icon name={c.icon} className="size-9" /></span>}</div>; })}</div>;

export const Quilt = ({ children, to }: { children: ReactNode; to?: (key: string) => string }) => <div className="quilt -mb-16 grid lg:grid-cols-[minmax(27rem,.8fr)_1fr]">
  <Strip /><div className="flex flex-col justify-center py-4 lg:py-8">{children}</div>
  <div className="hidden overflow-clip lg:block"><div className="sticky top-16 h-[calc(100dvh-4rem)] min-h-[40rem]"><Cloth to={to} /></div></div>
</div>;
