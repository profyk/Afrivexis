import Link from "./link";
import { choices } from "./lib/server";
import { Preferences } from "./preferences";

/** The small footer of the admin panel and the merchant portal. */
export async function SlimFooter({ links }: { links: [string, string][] }) {
  const { lang, low } = await choices();
  return <footer className="on-navy mt-16 bg-navy text-white"><div aria-hidden="true" className="weave" /><div className="wrap flex flex-wrap items-center justify-between gap-x-10 gap-y-4 py-6"><Preferences lang={lang} low={low} />
    <ul className="flex flex-wrap gap-x-6">{links.map(([href, l]) => <li key={href}><Link href={href} className="inline-block py-1.5 hover:underline">{l}</Link></li>)}</ul></div></footer>;
}
