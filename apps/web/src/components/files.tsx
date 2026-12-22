"use client";
import { useId } from "react";
import { type Row } from "@afrivexis/shared";
import { Act, useAct, useApp, useLoad } from "./client";
/** Opens a private file with a link that works for one minute. */
export function OpenFile({ id, name }: { id: string; name: string }) { const { api } = useApp(); return <Act className="link text-left" run={async () => { const w = window.open("", "_blank"); try { const { url } = await api(`/files/${id}`); if (w) { w.opener = null; w.location.href = url; } } catch (e) { w?.close(); throw e; } }}>{name}</Act>; }
export function FilePick({ org, purpose, value, onChange, label = "Files" }: { org: string; purpose: string; value: string[]; onChange: (v: string[]) => void; label?: string }) {
  const { api, meta } = useApp(), files = useLoad<Row[]>(meta.uploads.enabled ? `/organisations/${org}/files` : null), { act, busy } = useAct(), id = useId();
  if (!meta.uploads.enabled) return <p className="rounded-[8px] bg-mist px-4 py-3 text-soft">File uploads open once our virus scanner is running. Describe the document in words for now.</p>;
  return <fieldset className="space-y-2"><legend className="font-semibold">{label}</legend>{files.data?.filter((f) => f.purpose === purpose || value.includes(f.id)).map((f) => <label key={f.id} className="flex items-center gap-3"><input type="checkbox" className="size-5 accent-navy" checked={value.includes(f.id)} onChange={(e) => onChange(e.target.checked ? [...value, f.id] : value.filter((x) => x !== f.id))} />{f.filename}</label>)}<label htmlFor={id} className="btn btn-line btn-small">{busy ? "Uploading and scanning…" : "Upload a file"}</label><input id={id} type="file" className="sr-only" disabled={busy} accept=".pdf,.png,.jpg,.jpeg,.docx,.xlsx" onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ""; if (file) act(async () => { const d = new FormData(); d.append("file", file); d.append("purpose", purpose); const f = await api(`/organisations/${org}/files`, { method: "POST", body: d }); files.reload(); onChange([...value, f.id]); }); }} /><p className="text-[.925rem] text-soft">PDF, picture, Word or Excel, up to {meta.uploads.max_mb} MB.</p></fieldset>;
}
