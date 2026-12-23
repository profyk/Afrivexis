"use client";
import Link from "@/components/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import type { Key, Row } from "@afrivexis/shared";
import { supabase } from "@/lib/supabase";
import { useApp } from "./client";
import { START, type Place } from "@/lib/places";
import { ThemeButton } from "./theme";

const MAIN: [Key, string, string?][] = [["nav.opportunities", "/opportunities"], ["nav.companies", "/companies", "companies"], ["nav.sectors", "/sectors", "sector_pages"], ["nav.investment", "/investment", "investor_directory"], ["nav.learn", "/learn"], ["nav.start", "/start"]];

const NAME: Record<Place, string> = { site: "", admin: "Admin", portal: "Merchant" };

export function Header() {
  const { place, me, signedIn, meta, t } = useApp();
  const path = usePathname();
  const [openOn, setOpenOn] = useState<string | null>(null);
  const open = openOn === path, setOpen = (x: boolean) => setOpenOn(x ? path : null);
  useEffect(() => { if (!open) return; const f = (e: KeyboardEvent) => e.key === "Escape" && setOpenOn(null); addEventListener("keydown", f); return () => removeEventListener("keydown", f); }, [open]);
  const portal: [string, string][] = [["/portal/post", "Post something"], ["/portal/posts", "My posts"], ["/opportunities", t("nav.opportunities")], ...(meta.features.companies ? [["/companies", t("nav.companies")] as [string, string]] : []), ...(meta.features.investor_directory ? [["/investment", t("nav.investment")] as [string, string]] : [])];
  const main: [string, string][] = place === "admin" ? [] : place === "portal" ? portal : MAIN.filter(([, , f]) => !f || meta.features[f]).map(([k, href]) => [href, t(k)]);
  const mine: [string, string][] = !me ? [] : place === "admin" ? [["/admin", "Dashboard"], ["/account/security", "Security"]] : [
    ...(place === "portal" ? [["/portal", "Portal home"] as [string, string]] : []), ["/account", t("nav.home")], ...(me.staff ? [["/admin", t("nav.admin")] as [string, string]] : []),
    ...me.organisations.map((o: Row) => [`/orgs/${o.id}`, o.name] as [string, string]), ["/orgs/new", "Open a merchant account"], ["/account/saved", t("nav.saved")],
    ...(meta.features.messaging ? [["/messages", t("nav.messages")] as [string, string]] : []), ["/account/notifications", `${t("nav.notifications")}${me.unread ? ` (${me.unread})` : ""}`], ["/account/profile", t("nav.account")],
  ];
  const item = "block rounded-[8px] px-3 py-2.5 hover:bg-sky aria-[current=page]:bg-sky aria-[current=page]:font-semibold";
  return <header className="sticky top-0 z-40 border-b border-line bg-surface">
    <div className="wrap flex h-16 items-center gap-3">
      <Link href={place === "site" ? "/" : START[place]} className="flex shrink-0 items-center gap-2.5"><img src="/brand/mark.webp" alt="" width={50} height={27} className="skip-low h-[27px] w-auto dark:hidden" /><img src="/brand/mark-dark.webp" alt="" width={50} height={30} loading="lazy" className="skip-low hidden h-[30px] w-auto dark:block" /><span className="font-head text-[1.2rem] font-semibold tracking-tight text-head">Afrivexis</span>{place !== "site" && <span className="whitespace-nowrap rounded-[6px] bg-navy px-2 py-0.5 text-[.85rem] font-semibold text-white">{NAME[place]}</span>}</Link>
      <nav aria-label="Main" className="hidden whitespace-nowrap lg:flex xl:ml-4 xl:gap-1">{main.map(([href, l]) => <Link key={href} href={href} aria-current={(path === href || path.startsWith(`${href}/`)) ? "page" : undefined} className="rounded-[8px] px-1.5 py-2 font-medium hover:bg-sky lg:max-xl:text-[.9rem] xl:px-2.5 aria-[current=page]:text-blue aria-[current=page]:underline aria-[current=page]:decoration-gold aria-[current=page]:decoration-2 aria-[current=page]:underline-offset-8">{l}</Link>)}</nav>
      <div className="ml-auto flex items-center gap-2"><ThemeButton className="max-sm:hidden" />
        {signedIn === false && <><Link href="/sign-in" className="hidden whitespace-nowrap px-2 py-2 font-medium hover:underline sm:block xl:px-3">{t("auth.sign_in")}</Link>{place !== "admin" && <Link href="/sign-up" className={`btn btn-main btn-small ${place === "portal" ? "max-sm:hidden" : ""}`}>{t("auth.sign_up")}</Link>}</>}
        {me && <Link href={place === "admin" ? "/account/security" : "/account"} className="hidden max-w-44 truncate px-3 py-2 font-medium hover:underline sm:block lg:max-xl:hidden">{me.display_name}</Link>}
        <button type="button" className={`btn btn-line btn-small ${me ? "" : "lg:hidden"}`} aria-expanded={open} aria-controls="menu" onClick={() => setOpen(!open)}>{open ? t("nav.close") : t("nav.menu")}{!!me?.unread && <span className="size-2 rounded-full bg-gold"><span className="sr-only">New notifications</span></span>}</button>
      </div>
    </div>
    {open && <nav id="menu" aria-label="Menu" className="absolute inset-x-0 max-h-[calc(100dvh-4rem)] overflow-y-auto border-b border-line bg-surface shadow-lg"><div className="wrap grid gap-x-8 gap-y-2 py-4 sm:grid-cols-2">
      {!!mine.length && <ul>{mine.map(([href, l]) => <li key={href}><Link href={href} className={item} aria-current={path === href ? "page" : undefined}>{l}</Link></li>)}<li><button type="button" className={`${item} w-full text-left`} onClick={async () => { await supabase().auth.signOut({ scope: "local" }); location.assign("/"); }}>{t("auth.sign_out")}</button></li></ul>}
      <ul>{main.map(([href, l]) => <li key={href}><Link href={href} className={item} aria-current={(path === href || path.startsWith(`${href}/`)) ? "page" : undefined}>{l}</Link></li>)}
        {place === "site" ? <><li><Link href="/portal" className={item}>Merchant portal</Link></li>{meta.features.stories && <li><Link href="/news" className={item}>Tutorials and news</Link></li>}{meta.features.events && <li><Link href="/events" className={item}>{t("nav.events")}</Link></li>}{meta.features.assistant && <li><Link href="/assistant" className={item}>{t("nav.assistant")}</Link></li>}{meta.features.country_figures && <li><Link href="/countries" className={item}>{t("nav.countries")}</Link></li>}</> : <li><Link href="/" className={item}>Afrivexis website</Link></li>}
        <li><Link href="/help" className={item}>{t("nav.help")}</Link></li><li className="sm:hidden"><ThemeButton wide className={item} /></li>{signedIn === false && <li><Link href="/sign-in" className={item}>{t("auth.sign_in")}</Link></li>}</ul>
    </div></nav>}
  </header>;
}
