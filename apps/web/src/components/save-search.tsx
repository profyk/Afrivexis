"use client";
import Link from "@/components/link";
import { useState } from "react";
import type { Row } from "@afrivexis/shared";
import { Modal, useApp } from "./client";
import { Form } from "./form";
export function SaveSearch({ filters }: { filters: Row }) {
  const { api, signedIn } = useApp();
  const [open, set] = useState(false);
  if (signedIn === false) return <Link className="link" href="/sign-up">Join free to get alerts for this search</Link>;
  return <><button type="button" className="btn btn-line btn-small" onClick={() => set(true)}>Get alerts for this search</button>
    <Modal open={open} onClose={() => set(false)} title="Get alerts for this search"><Form oneColumn fields={[{ name: "name", label: "Name this search", required: true }, { name: "frequency", label: "How often", kind: "select", required: true, options: [{ value: "instant", label: "As soon as possible" }, { value: "daily", label: "Once a day" }, { value: "weekly", label: "Once a week" }] }]} start={{ name: filters.q ?? "", frequency: "daily" }} submit="Save search" done="Saved. We will tell you when something new matches."
      send={async (v) => { await api("/opportunities/searches", { method: "POST", body: { ...v, filters } }); set(false); }} /></Modal></>;
}
