import type { Metadata } from "next";
import Link from "../link";
import { Icon } from "../icon";
export const metadata: Metadata = { title: "Opening soon", robots: { index: false } };

/** What someone pressed, by the first part of its address, in words that finish "… open soon". */
const NAMES: Record<string, string> = { account: "Your account and saved listings", orgs: "Business accounts", messages: "Messages", people: "Member profiles", assistant: "The research assistant", support: "Our help desk", groups: "Group conversations", impact: "Your personal plan and mentors", results: "Member results", "delete-account": "Account settings", rfqs: "Quotation requests", investment: "Investor accounts", "reset-password": "Accounts", recover: "Accounts", invitations: "Invitations", join: "Invitations", saved: "Saved listings", notifications: "Notifications" };
const OPEN = [["/opportunities", "Search open tenders", "search-outline"], ["/learn", "Read the free lessons", "school-outline"], ["/start", "Start a business, step by step", "bulb-outline"], ["/readiness", "See which papers tenders ask for", "shield-checkmark-outline"], ["/trade", "Check African trade rules", "trending-up-outline"], ["/help", "Find answers in Help", "checkmark-outline"]];
export default async function Soon({ searchParams }: { searchParams: Promise<{ for?: string }> }) {
  const name = NAMES[(await searchParams).for ?? ""];
  return <div className="wrap max-w-4xl py-14"><h1>{name ? `${name}: opening soon` : "This part opens soon"}</h1><p className="mt-3 max-w-2xl text-soft">It needs an account, and accounts are not switched on yet. Everything below is open now, free and without signing in.</p>
    <ul className="mt-8 grid gap-3 sm:grid-cols-2">{OPEN.map(([href, text, icon]) => <li key={href} className="card card-link flex items-center gap-4"><Icon name={icon} className="size-7 shrink-0 text-bronze" /><Link href={href} className="cover font-head font-semibold">{text}</Link></li>)}</ul></div>;
}
