"use client";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { Area, type NavItem } from "./area";
import { useApp } from "./client";

/** Pages with a frame of their own, or where someone does one thing only, such as signing in. */
const OWN = /^\/(orgs\/(?!new(\/|$))[^/]+|sign-in|sign-up|reset-password|auth|welcome|recover|invitations|join|soon)(\/|$)/;
const ICONS = { Explore: "earth-outline", "Learn and grow": "school-outline", "Work and sell": "storefront-outline", Settings: "settings-outline" };

/** Once someone is signed in, every page stands inside their own menu. The public menu and the large footer are for visitors. */
export function Frame({ children }: { children: ReactNode }) {
  const { inside, place, me, meta: { features: f } } = useApp(), path = usePathname();
  if (!inside || place === "admin" || OWN.test(path)) return <>{children}</>;
  const portal = place === "portal", all: [href: string, label: string, icon?: string, group?: string, on?: unknown, count?: number][] = [
    ...(portal ? [["/portal", "Portal home", "home-outline"], ["/portal/post", "Post something", "add-circle-outline"], ["/portal/posts", "My posts", "newspaper-outline"], ["/orgs", "Merchant accounts", "storefront-outline"], ["/opportunities", "Find opportunities", "search-outline"]] as [string, string, string][]
      : [["/account", "Home", "home-outline"], ["/opportunities", "Find opportunities", "search-outline"]] as [string, string, string][]),
    ["/feed?view=for_you", "News feed", "newspaper-outline", undefined, !portal && f.feed], ["/companies", "Companies", "business-outline", undefined, f.companies], ["/account/saved", "Saved and alerts", "bookmark-outline"], ["/account/notifications", "Notifications", "notifications-outline", undefined, true, me?.unread], ["/messages", "Messages", "chatbubbles-outline", undefined, f.messaging],
    ["/products", "Products and machinery", undefined, "Explore", f.companies], ["/sectors", "Industries", undefined, "Explore", f.sector_pages], ["/investment", "Investors", undefined, "Explore", f.investor_directory], ["/farmers", "Buy from farmers", undefined, "Explore", f.farming], ["/transport", "Find transport", undefined, "Explore", f.transport], ["/mining-oil-gas", "Mining, oil and gas", undefined, "Explore", f.extractives], ["/events", "Events", undefined, "Explore", f.events],
    ...(portal ? [] : [["/work", "Sites and finished work", undefined, "Explore", f.showcases], ["/countries", "Country figures", undefined, "Explore", f.country_figures],
      ["/learn", "Lessons", undefined, "Learn and grow"], ["/start", "Start here", undefined, "Learn and grow"], ["/impact", "My plan and skills", undefined, "Learn and grow", f.impact], ["/future", "Shape your future", undefined, "Learn and grow"], ["/gaps", "Gaps to fill", undefined, "Learn and grow", f.gaps], ["/money", "Money skills", undefined, "Learn and grow"], ["/news", "Tutorials and news", undefined, "Learn and grow", f.stories], ["/assistant", "Research assistant", undefined, "Learn and grow", f.assistant], ["/groups", "Groups", undefined, "Learn and grow", f.groups], ["/account/results", "My results", undefined, "Learn and grow", f.results],
      ["/orgs", "Merchant accounts", undefined, "Work and sell"]] as [string, string, undefined, string, unknown?][]),
    ["/people", "People", undefined, "Work and sell", f.messaging], ["/project", "Plan a project", undefined, "Work and sell", !portal && f.business_matching], ["/portal/investors", "Investor page", undefined, "Work and sell", f.investor_directory],
    ["/account/profile", "Profile", undefined, "Settings"], ["/account/feed", "My news feed", undefined, "Settings", f.feed], ["/account/plan", "Plan", undefined, "Settings"], ["/account/invoices", "Invoices", undefined, "Settings"], ["/account/security", "Security", undefined, "Settings"], ["/account/privacy", "Privacy and data", undefined, "Settings"], ["/account/reports", "My reports", undefined, "Settings"]];
  const nav = all.filter(([, , , , on = true]) => on).map(([href, label, icon, group, , count]): NavItem => ({ href, label, icon, group, count }));
  return <Area title={me?.display_name ?? "Your account"} nav={nav} icons={ICONS}>{children}</Area>;
}
/** One thing for visitors and another for members, such as the footer. */
export function Either({ visitor, member }: { visitor: ReactNode; member: ReactNode }) { return <>{useApp().inside ? member : visitor}</>; }
