import type { Row } from "@afrivexis/shared";
import Link from "@afrivexis/ui/link";

/** The founder's photo, portrait, 4 by 5. A new one gets a new file name, because browsers keep the old file. Set to null to show the panel alone. */
const PHOTO: string | null = "/brand/founder.webp";
export const FounderPhoto = ({ name, lazy }: { name: string; lazy?: boolean }) => PHOTO && <img src={PHOTO} alt={name} width={640} height={800} loading={lazy ? "lazy" : undefined} className="skip-low aspect-[4/5] w-full object-cover" />;

/** The start of the story, up to its first heading. The rest is on the founder's own page. */
export function FounderCard({ fields: f }: { fields: Row }) {
  const name: string = f["founder.name"], story: string = f["founder.story"];
  if (!name || !story) return null;
  const [opening, ...rest] = story.split(/^## /m);
  return <section className="mt-12" aria-labelledby="founder"><h2 id="founder">Our founder</h2>
    <div className="card mt-4 grid overflow-hidden !p-0 md:grid-cols-[17rem_1fr]">
      <div className="flex flex-col bg-navy text-white"><FounderPhoto name={name} lazy /><div className="flex grow flex-col justify-end px-6 pb-7 pt-8"><p className="font-head text-[1.6rem] font-semibold leading-tight">{name}</p>{f["founder.role"] && <p className="mt-2 text-[#dbe4f5]">{f["founder.role"]}</p>}</div><div aria-hidden="true" className="weave" /></div>
      <div className="space-y-4 px-6 py-7 md:px-8">{f["founder.tagline"] && <p className="font-head text-[1.25rem] font-medium leading-snug text-head">{f["founder.tagline"]}</p>}{opening.trim().split(/\n\s*\n/).map((p, i) => <p key={i}>{p}</p>)}{!!rest.length && <p className="pt-1"><Link className="btn btn-main" href="/about/founder">Read the full story</Link></p>}</div>
    </div></section>;
}
