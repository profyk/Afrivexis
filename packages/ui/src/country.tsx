"use client";
import { useEffect, useId, useRef, useState, useSyncExternalStore, type KeyboardEvent } from "react";
import { findCountry, type Option } from "@afrivexis/shared";
import { Flag } from "./flag";

export type Country = Option & { group?: string };
const never = () => () => {};
type Props = { id?: string; options: Country[]; value?: string | null; start?: string; onChange?: (code: string | null) => void; name?: string; required?: boolean; none?: string; placeholder?: string; autoComplete?: string; "aria-describedby"?: string; "aria-invalid"?: boolean; "aria-required"?: boolean };

/** Choose a country from a list with flags, or type a part of its name. Give `value` and `onChange`, or `name` and `start` inside a plain form. Before any script loads it is an ordinary list. */
export function CountryPick({ id: given, options, value, start = "", onChange, name, required, none, placeholder = "Choose or type a country", autoComplete = "off", ...aria }: Props) {
  const own = useId(), id = given ?? own, ready = useSyncExternalStore(never, () => true, () => false);
  const [inside, setInside] = useState(start), [open, setOpen] = useState(false), [typed, setTyped] = useState<string | null>(null), [at, setAt] = useState(0), list = useRef<HTMLDivElement>(null);
  const code = value === undefined ? inside : value ?? "", chosen = options.find((o) => o.value === code), all: Country[] = none ? [{ value: "", label: none }, ...options] : options;
  const shown = typed ? findCountry(options, typed) : all, active = open ? shown[Math.min(at, shown.length - 1)] : undefined, groups = [...new Set(shown.map((o) => o.group))];
  useEffect(() => { if (open) list.current?.querySelector('[data-at="true"]')?.scrollIntoView({ block: "nearest" }); }, [open, at, typed]);

  const pick = (o?: Country) => { if (o) { setInside(o.value); onChange?.(o.value || null); } setOpen(false); setTyped(null); };
  const show = () => { if (open) return; setAt(Math.max(0, all.findIndex((o) => o.value === code))); setOpen(true); };
  /** On leaving, a full name or the only match counts. An emptied box means no country, where that is allowed. Anything else goes back to the last choice. */
  const leave = () => { if (typed === null) return setOpen(false); const found = findCountry(options, typed); pick(!typed.trim() ? (required ? undefined : { value: "", label: "" }) : found.length === 1 || found[0]?.label.toLowerCase() === typed.trim().toLowerCase() ? found[0] : undefined); };
  function key(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); if (!open) return show(); setAt(Math.max(0, Math.min(shown.length - 1, at + (e.key === "ArrowDown" ? 1 : -1)))); }
    else if (e.key === "Enter" && open) { e.preventDefault(); if (active) pick(active); }
    else if (e.key === "Escape" && open) { e.preventDefault(); e.stopPropagation(); setOpen(false); setTyped(null); }
  }
  if (!ready) return <select id={id} name={name} required={required} defaultValue={code} className="field" {...aria}><option value="">{none ?? "Choose a country"}</option>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>;
  const flag = typed === null && !!chosen;
  return <div className="relative">
    {name && <input type="hidden" name={name} value={code} />}
    {flag && <Flag code={chosen.value} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2" />}
    <input id={id} type="text" role="combobox" aria-autocomplete="list" aria-expanded={open && !!shown.length} aria-controls={`${id}-list`} aria-activedescendant={active ? `${id}-${active.value}` : undefined} {...aria} required={required} autoComplete={autoComplete} spellCheck={false}
      className={`field pr-9 ${flag ? "!pl-12" : ""}`} placeholder={chosen?.label ?? none ?? placeholder} value={typed ?? chosen?.label ?? ""}
      onFocus={(e) => e.target.select()} onClick={show} onBlur={leave} onKeyDown={key} onChange={(e) => { setTyped(e.target.value); setAt(0); setOpen(true); }} />
    <svg aria-hidden="true" viewBox="0 0 20 20" className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 fill-none stroke-soft stroke-2"><path d="m5 7.5 5 5 5-5" /></svg>
    {open && !!shown.length && <div ref={list} id={`${id}-list`} role="listbox" aria-label="Countries" className="absolute inset-x-0 z-30 mt-1 max-h-72 overflow-y-auto overscroll-contain rounded-[10px] border border-edge bg-surface py-1 shadow-xl" onMouseDown={(e) => e.preventDefault()}>
      {groups.map((g) => { const some = shown.filter((o) => o.group === g).map((o) => { const here = o === active; return <div key={o.value} id={`${id}-${o.value}`} role="option" aria-selected={o.value === code} data-at={here || undefined} onClick={() => pick(o)} onMouseMove={() => { if (!here) setAt(shown.indexOf(o)); }} className={`flex min-h-11 cursor-pointer items-center gap-3 px-3 py-1.5 ${here ? "bg-sky" : ""} ${o.value === code ? "font-semibold" : ""}`}>{o.value ? <Flag code={o.value} /> : <span className="w-6 shrink-0" />}<span>{o.label}</span></div>; });
        return g ? <div key={g} role="group" aria-label={g}><p aria-hidden="true" className="mt-1 border-t border-line px-3 pb-1 pt-2.5 text-[.9rem] font-semibold text-soft">{g}</p>{some}</div> : some; })}</div>}
    {open && !shown.length && <p role="status" className="mt-1.5 text-[.925rem] text-soft">No country has this name. Check the spelling, or clear the box to see them all.</p>}
  </div>;
}
