import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { PageHead } from "@afrivexis/ui/ui";
import { meta } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "For institutions", description: "NGOs, chambers, universities, funders and support organisations: run programmes and report real results.", alternates: { canonical: "/institutions" } };
export default async function Institutions() {
  const { features: f } = await meta();
  const items: [string, string, boolean][] = [["Run a programme", "Invite people into a group, set milestones and see progress. Each person chooses what they share with you.", f.programmes], ["Report real results", "Every number names its source and method. Small groups stay hidden so nobody can be identified.", f.results], ["Share your calls", "Post grants, training, jobs and projects. A second person checks each one before it goes live.", true], ["Host events", "Webinars, workshops and trade missions, with sign-up and attendance.", f.events], ["Teach money and business", "Sponsored lessons that our team reads first and always labels.", f.campaigns], ["Connect your own systems", "Send and receive data with an API key.", f.partner_api]];
  return <div className="wrap py-8"><PageHead title="For institutions" intro="NGOs, chambers, universities, funders, banks and support organisations."><Link className="btn btn-main" href="/orgs/new">Add your institution</Link></PageHead>
    <ul className="grid gap-x-10 md:grid-cols-2">{items.filter((x) => x[2]).map(([h, t]) => <li key={h} className="border-t border-line py-5"><h2 className="text-[1.15rem]">{h}</h2><p className="mt-1 text-soft">{t}</p></li>)}</ul>
    <p className="mt-6 max-w-2xl">You can start straight away. Until our team confirms who you are, your pages say “Institution not confirmed”. Government bodies have <Link className="link" href="/governments">their own page</Link>.</p></div>;
}
