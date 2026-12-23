"use client";
import { useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import { AFRICA, ApiError, byLabel, clean, countryName, fromLocalInput, missing, toLocalInput, type Field, type Option, type Row } from "@afrivexis/shared";
import { useApp } from "./client";
import { CountryPick, type Country } from "./country";
import { Flag } from "./flag";
import { Password } from "./password";

const none: string[] = [];
function useOptions(f: Field, country?: string): Country[] {
  const { meta } = useApp();
  switch (f.kind) {
    case "country": case "countries": {
      const shut = new Set(f.joining ? meta.countries.filter((c: Row) => c.status === "paused").map((c: Row) => c.code) : []);
      const here = AFRICA.filter((c) => !shut.has(c)).map((value): Country => ({ value, label: countryName(value) })).sort(byLabel);
      const far = f.world || f.anywhere ? (meta.seller_countries ?? []).map((c: Row): Country => ({ value: c.code, label: c.name, group: "Outside Africa" })).sort(byLabel) : [];
      return [...here, ...far];
    }
    case "region": return meta.regions.filter((r: Row) => !country || r.country_code === country).map((r: Row) => ({ value: r.id, label: r.name }));
    case "sector": case "sectors": return meta.sectors.map((s: Row) => ({ value: s.id, label: s.parent_id ? `${meta.sectors.find((p: Row) => p.id === s.parent_id)?.name ?? ""}: ${s.name}` : s.name })).sort(byLabel);
    default: return f.options ?? [];
  }
}

export function Input({ f, value, onChange, error, country }: { f: Field; value: unknown; onChange: (v: unknown) => void; error?: string; country?: string }) {
  const id = useId(), options = useOptions(f, country);
  const about = [f.help && `${id}h`, error && `${id}e`].filter(Boolean).join(" ") || undefined;
  const aria = { id, "aria-describedby": about, "aria-invalid": error ? true : undefined, "aria-required": f.required || undefined } as const;
  const help = <>{f.help && <p id={`${id}h`} className="text-[.925rem] text-soft">{f.help}</p>}{error && <p id={`${id}e`} className="text-[.925rem] font-semibold text-bad">{error}</p>}</>;
  const mark = f.required ? null : <span className="font-normal text-soft"> (optional)</span>;
  const v = value as string | undefined;

  if (f.kind === "check") return <div className="space-y-1"><label className="flex items-start gap-3 py-1"><input type="checkbox" {...aria} className="mt-1 size-5 shrink-0 accent-tick" checked={!!value} onChange={(e) => onChange(e.target.checked)} /><span className="font-medium">{f.label}</span></label>{help}</div>;
  if (f.kind === "choice") return <fieldset className="space-y-2" aria-describedby={about}><legend className="font-semibold">{f.label}{mark}</legend>{help}<div className="grid gap-3 sm:grid-cols-2">{options.map((o) => <label key={o.value} className={`flex gap-3 rounded-[12px] border p-4 ${v === o.value ? "border-tick bg-sky ring-1 ring-tick" : "border-edge hover:bg-mist"}`}><input type="radio" name={id} className="mt-1 size-5 shrink-0 accent-tick" checked={v === o.value} onChange={() => onChange(o.value)} /><span><span className="font-head block font-semibold">{o.label}</span>{o.text && <span className="text-[.95rem] text-soft">{o.text}</span>}</span></label>)}</div></fieldset>;
  if (f.kind === "many") { const list = (value as string[]) ?? none; return <fieldset className="space-y-2" aria-describedby={about}><legend className="font-semibold">{f.label}{mark}</legend>{help}<div className="flex flex-wrap gap-2">{options.map((o) => <label key={o.value} className={`flex min-h-10 items-center gap-2 rounded-[8px] border px-3 py-1.5 ${list.includes(o.value) ? "border-navy bg-sky font-semibold" : "border-edge"}`}><input type="checkbox" className="size-4 accent-tick" checked={list.includes(o.value)} onChange={(e) => onChange(e.target.checked ? [...list, o.value] : list.filter((x) => x !== o.value))} />{o.label}</label>)}</div></fieldset>; }
  if (f.kind === "country") return <div className="space-y-1.5"><label htmlFor={id} className="block font-semibold">{f.label}{mark}</label>{help}<CountryPick {...aria} options={options} value={v ?? null} none={f.required ? undefined : "Not chosen"} onChange={onChange} /></div>;
  if (f.kind === "sectors" || f.kind === "countries") { const list = (value as string[]) ?? none; return <div className="space-y-1.5"><label htmlFor={id} className="block font-semibold">{f.label}{mark}</label>{help}
    {!!list.length && <ul className="flex flex-wrap gap-2">{list.map((x) => { const l = options.find((o) => o.value === x)?.label ?? x; return <li key={x} className="flex items-center gap-2 rounded-[8px] bg-sky py-1 pl-3 pr-1 text-[.95rem]">{f.kind === "countries" && <Flag code={x} />}{l}<button type="button" className="rounded px-2 py-1 font-semibold text-head hover:bg-surface" onClick={() => onChange(list.filter((y) => y !== x))}><span aria-hidden>×</span><span className="sr-only">Remove {l}</span></button></li>; })}</ul>}
    {f.kind === "countries" ? <CountryPick {...aria} options={options.filter((o) => !list.includes(o.value))} value={null} placeholder="Choose or type a country to add" onChange={(x) => x && onChange([...list, x])} /> : <select {...aria} className="field" value="" onChange={(e) => e.target.value && onChange([...list, e.target.value])}><option value="">Choose one to add</option>{options.filter((o) => !list.includes(o.value)).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>}</div>; }
  if (f.kind === "rows") { const rows = (value as Row[]) ?? []; return <fieldset className="space-y-3"><legend className="font-semibold">{f.label}{mark}</legend>{help}
    {rows.map((r, i) => <div key={i} className="rounded-[10px] bg-mist p-4"><div className="grid gap-4 sm:grid-cols-2">{f.of!.filter((x) => !x.when || x.when(r)).map((x) => <div key={x.name} className={x.kind === "long" ? "sm:col-span-2" : ""}><Input f={x} value={r[x.name]} error={rowError(error, `${i}.${x.name}`)} onChange={(n) => onChange(rows.map((y, j) => j === i ? { ...y, [x.name]: n } : y))} /></div>)}</div><button type="button" className="link mt-3 text-bad" onClick={() => onChange(rows.filter((_, j) => j !== i))}>Remove<span className="sr-only"> number {i + 1}</span></button></div>)}
    <button type="button" className="btn btn-line btn-small" onClick={() => onChange([...rows, {}])}>{f.addLabel ?? "Add"}</button></fieldset>; }

  let control: ReactNode;
  if (f.kind === "long") control = <textarea {...aria} className="field min-h-32" rows={5} value={v ?? ""} maxLength={f.max} placeholder={f.placeholder} onChange={(e) => onChange(e.target.value)} />;
  else if (["select", "region", "sector"].includes(f.kind ?? "")) control = <select {...aria} className="field" value={v ?? ""} onChange={(e) => onChange(e.target.value || null)}><option value="">{f.required ? "Choose one" : "Not chosen"}</option>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>;
  else if (f.kind === "moment") control = <input {...aria} type="datetime-local" className="field" value={v?.includes("Z") || v?.includes("+") ? toLocalInput(v) : v ?? ""} onChange={(e) => onChange(fromLocalInput(e.target.value))} />;
  else {
    const type = { email: "email", url: "url", tel: "tel", date: "date", password: "password" }[f.kind as string] ?? "text";
    const numeric = f.kind === "number" || f.kind === "money";
    if (type === "password") control = <Password {...aria} name={f.name} autoComplete={f.name === "password" ? "new-password" : "current-password"} value={v ?? ""} maxLength={f.max} onChange={(e) => onChange(e.target.value)} />;
    else control = <input {...aria} type={type} name={f.name} className="field" inputMode={numeric ? "decimal" : undefined} autoComplete={{ email: "email", tel: "tel" }[f.kind as string] ?? "off"} value={Array.isArray(value) ? value.join(", ") : v ?? ""} maxLength={f.max} placeholder={f.placeholder ?? (f.kind === "url" ? "https://" : undefined)}
      onChange={(e) => onChange(numeric ? e.target.value.replace(/[^\d.]/g, "") : e.target.value)} />;
  }
  return <div className="space-y-1.5"><label htmlFor={id} className="block font-semibold">{f.label}{mark}{f.kind === "list" && <span className="font-normal text-soft">, separated by commas</span>}</label>{help}{control}</div>;
}
// Row problems arrive as "0.title=text" lines so that each one shows beside its own field.
const rowError = (all: string | undefined, key: string) => all?.split("\n").find((l) => l.startsWith(`${key}=`))?.slice(key.length + 1);

export function Form({ fields, start = {}, send, submit = "Save", done, extra, children, oneColumn }: { fields: Field[]; start?: Row; send: (v: Row, all: Row) => Promise<unknown>; submit?: string; done?: string; extra?: ReactNode; children?: (v: Row, set: (k: string, x: unknown) => void) => ReactNode; oneColumn?: boolean }) {
  const { say, meta } = useApp();
  const [v, setV] = useState<Row>(start), [errors, setErrors] = useState<Record<string, string>>({}), [problem, setProblem] = useState(""), [busy, setBusy] = useState(false);
  const top = useRef<HTMLDivElement>(null);
  const set = (k: string, x: unknown) => { setV((o) => ({ ...o, [k]: x, ...(k === "country_code" && { region_id: null }) })); setErrors((o) => { const n = { ...o }; delete n[k]; return n; }); };
  // Provinces are known for some countries only. Elsewhere the town says enough.
  const shown = fields.filter((f) => (!f.when || f.when(v)) && (f.kind !== "region" || meta.regions.some((r: Row) => r.country_code === (v.country_code ?? "ZA"))));
  function fail(list: Record<string, string>, text: string) {
    const flat: Record<string, string> = {};
    for (const [k, t] of Object.entries(list)) { const [head, ...rest] = k.split("."); flat[head] = rest.length ? [flat[head], `${rest.join(".")}=${t}`].filter(Boolean).join("\n") : t; }
    setErrors(flat); setProblem(text); setTimeout(() => top.current?.focus(), 0);
  }
  async function go(e: FormEvent) {
    e.preventDefault();
    const m = missing(fields, v);
    if (Object.keys(m).length) return fail(m, Object.keys(m).length === 1 ? "One answer is missing." : `${Object.keys(m).length} answers are missing.`);
    setBusy(true); setProblem("");
    try { await send(clean(fields, v), v); setErrors({}); if (done) say(done); } catch (x) { fail(x instanceof ApiError ? x.fields : {}, x instanceof Error ? x.message : "Something went wrong."); } finally { setBusy(false); }
  }
  return <form onSubmit={go} noValidate className="space-y-5">
    <div ref={top} tabIndex={-1} className="outline-none">{problem && <div role="alert" className="rounded-[10px] bg-badbg px-4 py-3 text-bad"><p className="font-semibold">{problem}</p>{Object.entries(errors).some(([k]) => !shown.some((f) => f.name === k)) && <ul className="mt-1 list-disc pl-5">{Object.entries(errors).filter(([k]) => !shown.some((f) => f.name === k)).map(([k, t]) => <li key={k}>{t}</li>)}</ul>}</div>}</div>
    <div className={`grid gap-5 ${oneColumn ? "" : "sm:grid-cols-2"}`}>{shown.map((f) => { const wide = oneColumn || ["long", "many", "choice", "sectors", "countries", "rows", "check"].includes(f.kind ?? "") || f.name === "title" || shown.length < 3; return <div key={f.name} className={`${wide ? "sm:col-span-full" : ""} ${f.group ? "sm:col-start-1" : ""} min-w-0 self-end`}>{f.group && <h3 className="mb-4 border-t border-line pt-5">{f.group}</h3>}<Input f={f.optionsFor ? { ...f, options: f.optionsFor(v) } : f} value={v[f.name]} error={errors[f.name]} country={v.country_code ?? "ZA"} onChange={(x) => set(f.name, x)} /></div>; })}</div>
    {children?.(v, set)}
    <div className="flex flex-wrap items-center gap-3"><button className="btn btn-main" disabled={busy}>{busy ? "Working…" : submit}</button>{extra}</div>
  </form>;
}
