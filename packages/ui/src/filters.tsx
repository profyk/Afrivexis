import Link from "./link";
import { CountryPick } from "./country";
import { useId, type ReactNode } from "react";
import { AFRICAN_COUNTRIES, type Option } from "@afrivexis/shared";
import { words } from "./lib/server";

/** A search form that works before any script loads. Put it in a `.finder` beside the results: on a laptop it stands at the side with every filter open. */
export async function Filters({ action, keep = {}, children, search, active }: { action: string; keep?: Record<string, string | undefined>; children: ReactNode; search: { value?: string; label: string }; active: boolean }) {
  const { t } = await words();
  return <form action={action} role="search" className="filters mb-8 rounded-[14px] bg-mist p-4">{Object.entries(keep).map(([k, v]) => v && <input key={k} type="hidden" name={k} value={v} />)}
    <div className="flex gap-2 lg:flex-col"><label className="sr-only" htmlFor="q">{search.label}</label><input id="q" name="q" type="search" className="field" defaultValue={search.value} placeholder={search.label} /><button className="btn btn-main">{t("act.search")}</button></div>
    <details className="mt-3" open={active || undefined}><summary className="inline-block py-1.5 font-semibold text-blue">{t("act.filter")}</summary><div className="mt-3 grid gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-1">{children}</div><div className="mt-4 flex flex-wrap items-center gap-4"><button className="btn btn-line">Show results</button><Link className="link" href={action}>{t("act.clear")}</Link></div></details></form>;
}
export function Pick({ name, label, value, options, any = "Any" }: { name: string; label: string; value?: string; options: Option[]; any?: string }) {
  const id = useId();
  return <div><label htmlFor={id} className="mb-1 block font-medium">{label}</label><select id={id} name={name} defaultValue={value ?? ""} className="field"><option value="">{any}</option>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></div>;
}
export function PickCountry({ name, label, value, options, any = "Any" }: { name: string; label: string; value?: string; options?: Option[]; any?: string }) {
  return <div><label htmlFor={`pick-${name}`} className="mb-1 block font-medium">{label}</label><CountryPick key={value} id={`pick-${name}`} name={name} start={value} none={any} options={options ?? AFRICAN_COUNTRIES()} /></div>;
}
export function Write({ name, label, value, placeholder, type }: { name: string; label: string; value?: string; placeholder?: string; type?: "date" }) {
  const id = useId();
  return <div><label htmlFor={id} className="mb-1 block font-medium">{label}</label><input id={id} type={type} name={name} defaultValue={value ?? ""} placeholder={placeholder} className="field" autoComplete="off" /></div>;
}
