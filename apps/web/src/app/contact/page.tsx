import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { ContactForm } from "@/components/contact-form";
import { Facts, PageHead } from "@afrivexis/ui/ui";
import { site } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Contact us", alternates: { canonical: "/contact" } };
export default async function Contact({ searchParams }: { searchParams: Promise<{ topic?: string }> }) {
  const [{ topic }, { fields: f }] = await Promise.all([searchParams, site()]);
  return <div className="wrap max-w-5xl py-8"><PageHead title="Contact us" intro={<>Many answers are in <Link className="link" href="/help">Help</Link>. We never ask for passwords or codes.</>} /><div className="relative grid gap-10 overflow-hidden lg:grid-cols-[1.5fr_1fr]"><ContactForm topic={topic && ["general", "support", "privacy", "paia", "partnership", "press", "report"].includes(topic) ? topic : "general"} /><aside><Facts items={[["Email", f["contact.email"]], ["Phone", f["contact.phone"]], ["Information officer", f["contact.information_officer"]], ["Address", f["company.address"]]]} /><p className="mt-4"><Link className="link" href="/offices">Our offices</Link></p></aside></div></div>;
}
