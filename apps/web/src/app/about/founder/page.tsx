import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Link from "@afrivexis/ui/link";
import { site } from "@afrivexis/ui/lib/server";
import { Prose } from "@afrivexis/ui/markdown";
import { FounderPhoto } from "@/components/founder";

export async function generateMetadata(): Promise<Metadata> {
  const { fields: f } = await site();
  return { title: f["founder.name"] ? `${f["founder.name"]}, our founder` : "Our founder", description: f["founder.tagline"], alternates: { canonical: "/about/founder" } };
}
export default async function FounderPage() {
  const { fields: f } = await site(), name: string = f["founder.name"];
  if (!name || !f["founder.story"]) notFound();
  const [signature, ...closing] = (f["founder.closing"] ?? "").split(/\n\s*\n/) as string[];
  return <>
    <section className="on-navy bg-navy text-white"><div className="wrap grid max-w-4xl items-end gap-x-12 gap-y-7 pt-10 md:grid-cols-[1fr_19rem]">
      <div className="md:pb-12"><p className="font-semibold text-gold">Our founder</p><h1 className="mt-2 text-white">{name}</h1>{f["founder.role"] && <p className="mt-2 text-[1.1rem] text-[#dbe4f5]">{f["founder.role"]}</p>}{f["founder.tagline"] && <p className="font-head mt-6 max-w-md text-[1.3rem] font-medium leading-snug">{f["founder.tagline"]}</p>}</div>
      <div className="mx-auto w-full max-w-xs overflow-hidden rounded-t-[14px]"><FounderPhoto name={name} /></div>
    </div><div aria-hidden="true" className="weave" /></section>
    <article className="wrap max-w-4xl py-12"><Prose>{f["founder.story"]}</Prose>
      {signature && <footer className="mt-10 max-w-[42rem] border-t border-line pt-6"><p className="whitespace-pre-line"><strong className="font-head block text-[1.2rem] font-semibold text-head">{signature.split("\n")[0]}</strong>{signature.split("\n").slice(1).join("\n")}</p>{closing.map((x) => <p key={x} className="font-head mt-4 text-[1.1rem] font-medium text-head">{x}</p>)}</footer>}
      <p className="mt-10"><Link className="link" href="/about">About Afrivexis</Link></p>
    </article></>;
}
