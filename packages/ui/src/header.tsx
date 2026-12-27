"use client";
import Link from "./link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { supabase } from "./lib/supabase";
import { useApp } from "./client";
import { isPublic, START } from "./lib/places";
import { ThemeButton } from "./theme";

export type Item = [href: string, label: string];

/** The bar at the top. Each app says which pages it lists: `main` for everyone, `mine` once signed in, `more` only in the menu. */
export function Bar({ name, main, mine, more, signUp = true, aside }: { aside?: [href: string, label: string]; name?: string; main: Item[]; mine: Item[]; more: Item[]; signUp?: boolean }) {
  const { place, me, signedIn, t } = useApp();
  const path = usePathname();
  const [openOn, setOpenOn] = useState<string | null>(null);
  const open = openOn === path, setOpen = (x: boolean) => setOpenOn(x ? path : null);
  useEffect(() => { if (!open) return; const f = (e: KeyboardEvent) => e.key === "Escape" && setOpenOn(null); addEventListener("keydown", f); return () => removeEventListener("keydown", f); }, [open]);
  const item = "block rounded-[8px] px-3 py-2.5 hover:bg-sky aria-[current=page]:bg-sky aria-[current=page]:font-semibold";
  return <header className="sticky top-0 z-40 border-b border-line bg-surface">
    <div className="wrap flex h-16 items-center gap-3">
      <Link href={isPublic(place) ? "/" : START[place]} className="flex shrink-0 items-center gap-2.5"><img src="/brand/mark.webp" alt="" width={50} height={27} className="skip-low h-[27px] w-auto dark:hidden" /><img src="/brand/mark-dark.webp" alt="" width={50} height={30} loading="lazy" className="skip-low hidden h-[30px] w-auto dark:block" /><span className="font-head text-[1.2rem] font-semibold tracking-tight text-head">Afrivexis</span>{name && <span className="whitespace-nowrap rounded-[6px] bg-navy px-2 py-0.5 text-[.85rem] font-semibold text-white">{name}</span>}</Link>
      <nav aria-label="Main" className="hidden whitespace-nowrap lg:flex xl:ml-3 2xl:gap-1">{main.map(([href, l]) => <Link key={href} href={href} aria-current={(path === href || path.startsWith(`${href}/`)) ? "page" : undefined} className="rounded-[8px] px-1.5 py-2 font-medium hover:bg-sky lg:max-xl:text-[.9rem] xl:px-2 2xl:px-2.5 aria-[current=page]:text-blue aria-[current=page]:underline aria-[current=page]:decoration-gold aria-[current=page]:decoration-2 aria-[current=page]:underline-offset-8">{l}</Link>)}</nav>
      <div className="ml-auto flex items-center gap-2"><ThemeButton className="max-sm:hidden" />
        {aside && signedIn === false && <a href={aside[0]} className="hidden whitespace-nowrap rounded-[8px] px-2.5 py-2 font-semibold text-bronze hover:bg-sun xl:block">{aside[1]}</a>}{signedIn === false && <><Link href="/sign-in" className="hidden whitespace-nowrap px-2 py-2 font-medium hover:underline sm:block xl:px-3">{t("auth.sign_in")}</Link>{signUp && <Link href="/sign-up" className={`btn btn-main btn-small ${name ? "max-sm:hidden" : ""}`}>{t("auth.sign_up")}</Link>}</>}
        {me && <Link href={place === "admin" ? "/account/security" : "/account"} className="hidden max-w-44 truncate px-3 py-2 font-medium hover:underline sm:block lg:max-xl:hidden">{me.display_name}</Link>}
        <button type="button" className={`btn btn-line btn-small ${me ? "" : "lg:hidden"}`} aria-expanded={open} aria-controls="menu" onClick={() => setOpen(!open)}>{open ? t("nav.close") : t("nav.menu")}{!!me?.unread && <span className="size-2 rounded-full bg-gold"><span className="sr-only">New notifications</span></span>}</button>
      </div>
    </div>
    {open && <nav id="menu" aria-label="Menu" className="absolute inset-x-0 max-h-[calc(100dvh-4rem)] overflow-y-auto border-b border-line bg-surface shadow-lg"><div className="wrap grid gap-x-8 gap-y-2 py-4 sm:grid-cols-2">
      {!!me && <ul>{mine.map(([href, l]) => <li key={href}><Link href={href} className={item} aria-current={path === href ? "page" : undefined}>{l}</Link></li>)}<li><button type="button" className={`${item} w-full text-left`} onClick={async () => { await supabase().auth.signOut({ scope: "local" }); location.assign("/"); }}>{t("auth.sign_out")}</button></li></ul>}
      <ul>{main.map(([href, l]) => <li key={href}><Link href={href} className={item} aria-current={(path === href || path.startsWith(`${href}/`)) ? "page" : undefined}>{l}</Link></li>)}
        {aside && <li><a href={aside[0]} className={item}>{aside[1]}</a></li>}{more.map(([href, l]) => <li key={href}><Link href={href} className={item}>{l}</Link></li>)}
        <li><Link href="/help" className={item}>{t("nav.help")}</Link></li><li className="sm:hidden"><ThemeButton wide className={item} /></li>{signedIn === false && <li><Link href="/sign-in" className={item}>{t("auth.sign_in")}</Link></li>}</ul>
    </div></nav>}
  </header>;
}
