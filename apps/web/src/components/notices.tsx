"use client";
import Link from "@/components/link";
import { useState } from "react";
import type { Row } from "@afrivexis/shared";
/** Notices that staff publish, such as planned maintenance. */
export function Notices({ items }: { items: Row[] }) {
  const [hidden, hide] = useState<string[]>([]);
  return <>{items.filter((n) => n.surface !== "app" && !hidden.includes(n.id)).map((n) => <div key={n.id} role={n.level === "urgent" || n.level === "critical" ? "alert" : "status"} className={`px-4 py-2.5 ${n.level === "info" ? "bg-sky" : "bg-warnbg"}`}><div className="wrap flex items-start justify-between gap-4"><p><strong>{n.title}</strong> {n.body} {n.link && <Link href={n.link} className="link">Read more</Link>}</p><button type="button" className="link shrink-0" onClick={() => hide([...hidden, n.id])}>Hide</button></div></div>)}</>;
}
