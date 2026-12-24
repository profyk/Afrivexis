import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { ContactForm } from "@/components/contact-form";
import { Facts, Note, PageHead } from "@afrivexis/ui/ui";
import { CONNECTED } from "@afrivexis/ui/lib/env";
import { site } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Contact us", alternates: { canonical: "/contact" } };
/** Until messages can reach our team, nobody should type one for nothing. */
const Waiting = () => <div className="space-y-6"><Note title="We cannot receive messages here yet">The contact form opens together with accounts. Until then, these pages answer most questions.</Note><ul className="rows">{[["/help", "Help", "How to search, what our labels mean, and how accounts work."], ["/safety", "Stay safe from scams", "Signs of a fake tender, job or grant, and who to report it to."], ["/legal/privacy", "Your personal information", "What we keep, why, and your rights."], ["/legal/paia-manual", "Ask for information (PAIA)", "What records exist and how to ask for them."], ["/partners", "Work with us", "Who we work with and how."]].map(([href, title, text]) => <li key={href} className="py-3.5"><Link className="link font-semibold" href={href}>{title}</Link><p className="text-soft">{text}</p></li>)}</ul></div>;
export default async function Contact({ searchParams }: { searchParams: Promise<{ topic?: string }> }) {
  const [{ topic }, { fields: f }] = await Promise.all([searchParams, site()]);
  return <div className="wrap max-w-5xl py-8"><PageHead title="Contact us" intro={<>Many answers are in <Link className="link" href="/help">Help</Link>. We never ask for passwords or codes.</>} /><div className="relative grid gap-10 overflow-hidden lg:grid-cols-[1.5fr_1fr]">{CONNECTED ? <ContactForm topic={topic && ["general", "support", "privacy", "paia", "partnership", "press", "report"].includes(topic) ? topic : "general"} /> : <Waiting />}<aside><Facts items={[["Email", f["contact.email"]], ["Phone", f["contact.phone"]], ["Information officer", f["contact.information_officer"]], ["Address", f["company.address"]]]} /><p className="mt-4"><Link className="link" href="/offices">Our offices</Link></p></aside></div></div>;
}
