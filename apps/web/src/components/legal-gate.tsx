"use client";
import Link from "@/components/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import type { Row } from "@afrivexis/shared";
import { Act, useApp } from "./client";
/** When staff publish an important change to a legal document, members read and accept it before going on. */
export function LegalGate({ children }: { children: ReactNode }) {
  const { me, api, reloadMe } = useApp();
  const path = usePathname();
  const waiting: Row[] = me?.legal_to_accept ?? [];
  if (!waiting.length || !/^\/(account|portal|orgs|messages|admin|rfqs|impact|investment|people)/.test(path) || path === "/account/privacy") return <>{children}</>;
  return <div className="wrap max-w-2xl py-10"><h1>Please read what has changed</h1><p className="mt-2 text-soft">You need to accept these before you go on. You can still download your data or delete your account under <Link className="link" href="/account/privacy">privacy choices</Link>.</p>
    <ul className="mt-6 space-y-4">{waiting.map((d) => <li key={d.slug} className="box"><h2>{d.title}</h2><p className="mt-1">{d.change_summary}</p><div className="mt-4 flex flex-wrap items-center gap-4"><Act className="btn btn-main" run={async () => { await api("/me/accept", { method: "POST", body: { document: d.slug, version: d.version } }); await reloadMe(); }}>I accept version {d.version}</Act><Link className="link" href={`/legal/${d.slug}`} target="_blank">Read the full document</Link></div></li>)}</ul></div>;
}
