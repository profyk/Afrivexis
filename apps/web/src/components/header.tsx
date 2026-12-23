"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import type { Key, Row } from "@afrivexis/shared";
import { supabase } from "@/lib/supabase";
import { useApp } from "./client";
import { ThemeButton } from "./theme";

const MAIN: [Key, string, string?][] = [["nav.opportunities", "/opportunities"], ["nav.companies", "/companies", "companies"], ["nav.sectors", "/sectors", "sector_pages"], ["nav.investment", "/investment", "investor_directory"], ["nav.learn", "/learn"], ["nav.start", "/start"]];

export function Header() {
  const { me, signedIn, meta, t } = useApp();
  const path = usePathname();
  const [openOn, setOpenOn] = useState<string | null>(null);
  const open = openOn === path, setOpen = (x: boolean) => setOpenOn(x ? path : null);
  useEffect(() => { if (!open) return; const f = (e: KeyboardEvent) => e.key === "Escape" && setOpenOn(null); addEventListener("keydown", f); return () => removeEventListener("keydown", f); }, [open]);
  const main = MAIN.filter(([, , f]) => !f || meta.features[f]);
  const mine: [string, string][] = me ? [
    ["/account", t("nav.home")], ...(me.staff ? [["/admin", t("nav.admin")] as [string, string]] : []),
    ...me.organisations.map((o: Row) => [`/orgs/${o.id}`, o.name] as [string, string]), ["/orgs/new", "Add an organisation"], ["/account/saved", t("nav.saved")],
    ...(meta.features.messaging ? [["/messages", t("nav.messages")] as [string, string]] : []), ["/account/notifications", `${t("nav.notifications")}${me.unread ? ` (${me.unread})` : ""}`], ["/account/profile", t("nav.account")],
  ] : [];
  const item = "block rounded-[8px] px-3 py-2.5 hover:bg-sky aria-[current=page]:bg-sky aria-[current=page]:font-semibold";
  return <header className="sticky top-0 z-40 border-b border-line bg-surface">
    <div className="wrap flex h-16 items-center gap-3">
      <Link href="/" className="flex shrink-0 items-center gap-2.5"><img src="/brand/mark.webp" alt="" width={50} height={27} className="skip-low h-[27px] w-auto dark:hidden" /><img src="/brand/mark-dark.webp" alt="" width={50} height={30} loading="lazy" className="skip-low hidden h-[30px] w-auto dark:block" /><span className="font-head text-[1.2rem] font-semibold tracking-tight text-head">Afrivexis</span></Link>
      <nav aria-label="Main" className="hidden whitespace-nowrap lg:flex xl:ml-4 xl:gap-1">{main.map(([k, href]) => <Link key={href} href={href} aria-current={path.startsWith(href) ? "page" : undefined} className="rounded-[8px] px-1.5 py-2 font-medium hover:bg-sky lg:max-xl:text-[.9rem] xl:px-2.5 aria-[current=page]:text-blue aria-[current=page]:underline aria-[current=page]:decoration-gold aria-[current=page]:decoration-2 aria-[current=page]:underline-offset-8">{t(k)}</Link>)}</nav>
      <div className="ml-auto flex items-center gap-2"><ThemeButton className="max-sm:hidden" />
        {signedIn === false && <><Link href="/sign-in" className="hidden whitespace-nowrap px-2 py-2 font-medium hover:underline sm:block xl:px-3">{t("auth.sign_in")}</Link><Link href="/sign-up" className="btn btn-main btn-small">{t("auth.sign_up")}</Link></>}
        {me && <Link href="/account" className="hidden max-w-44 truncate px-3 py-2 font-medium hover:underline sm:block lg:max-xl:hidden">{me.display_name}</Link>}
        <button type="button" className={`btn btn-line btn-small ${me ? "" : "lg:hidden"}`} aria-expanded={open} aria-controls="menu" onClick={() => setOpen(!open)}>{open ? t("nav.close") : t("nav.menu")}{!!me?.unread && <span className="size-2 rounded-full bg-gold"><span className="sr-only">New notifications</span></span>}</button>
      </div>
    </div>
    {open && <nav id="menu" aria-label="Menu" className="absolute inset-x-0 max-h-[calc(100dvh-4rem)] overflow-y-auto border-b border-line bg-surface shadow-lg"><div className="wrap grid gap-x-8 gap-y-2 py-4 sm:grid-cols-2">
      {!!mine.length && <ul>{mine.map(([href, l]) => <li key={href}><Link href={href} className={item} aria-current={path === href ? "page" : undefined}>{l}</Link></li>)}<li><button type="button" className={`${item} w-full text-left`} onClick={async () => { await supabase().auth.signOut({ scope: "local" }); location.assign("/"); }}>{t("auth.sign_out")}</button></li></ul>}
      <ul>{main.map(([k, href]) => <li key={href}><Link href={href} className={item} aria-current={path.startsWith(href) ? "page" : undefined}>{t(k)}</Link></li>)}
        {meta.features.events && <li><Link href="/events" className={item}>{t("nav.events")}</Link></li>}{meta.features.assistant && <li><Link href="/assistant" className={item}>{t("nav.assistant")}</Link></li>}{meta.features.country_figures && <li><Link href="/countries" className={item}>{t("nav.countries")}</Link></li>}
        <li><Link href="/help" className={item}>{t("nav.help")}</Link></li><li className="sm:hidden"><ThemeButton wide className={item} /></li>{signedIn === false && <li><Link href="/sign-in" className={item}>{t("auth.sign_in")}</Link></li>}</ul>
    </div></nav>}
  </header>;
}
