"use client";
import { useEffect, useState } from "react";
import type { Row } from "@afrivexis/shared";
import { useApp } from "./client";

const keep = (k: string, v: string) => { document.cookie = `${k}=${v}; path=/; max-age=31536000; samesite=lax${location.protocol === "https:" ? "; secure" : ""}`; };
/** Language and data use. Kept on this device, and on the account when signed in. */
export function Preferences({ lang, low }: { lang: string; low: boolean }) {
  const { api, me, meta, t } = useApp();
  const [list, setList] = useState<Row[]>([]);
  const on = meta.features.languages;
  useEffect(() => { if (on) api<Row[]>("/languages").then(setList, () => {}); }, [api, on]);
  const change = async (k: "lang" | "low", v: string) => {
    keep(k, v);
    if (me) await api("/me", { method: "PATCH", body: k === "lang" ? { ui_language: v } : { low_data: v === "1" } }).catch(() => {});
    location.reload();
  };
  return <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
    {on && list.length > 1 && <label className="flex items-center gap-3">{t("lang.label")}<select className="field w-auto text-ink" value={lang} onChange={(e) => change("lang", e.target.value)}>{list.map((l) => <option key={l.code} value={l.code}>{l.name}{l.status === "draft" ? " (draft)" : ""}</option>)}</select></label>}
    <label className="flex min-h-11 items-center gap-3"><input type="checkbox" className="size-5 accent-gold" checked={low} onChange={(e) => change("low", e.target.checked ? "1" : "0")} />{t("low.label")}<span className="text-[.925rem] text-[#d5def0]">No pictures or extra fonts</span></label>
  </div>;
}
