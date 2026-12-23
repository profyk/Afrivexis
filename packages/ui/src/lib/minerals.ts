import "server-only";
import type { Row } from "@afrivexis/shared";
import { CONNECTED } from "./env";
import FIRST from "./minerals.json"; // the guide the website starts with, until the backend serves what staff edit
import { need } from "./server";

export type Mineral = { slug: string; name: string; also: string; kind: string; find: string; looks: string; tell: string; uses: string[]; mined: string; careful: string; checked_on: string;
  pictures: { file: string; alt: string; from: string; url: string }[]; sources: { title: string; url: string }[]; places: { country_code: string; place: string; note: string; source_url: string }[] };
type Guide = { checked_on: string; minerals: Mineral[]; rules: Row[] };

/** The whole guide. It is small enough to read at once, and it opens without the backend. */
export async function guide(): Promise<Guide> {
  if (CONNECTED) return need<Guide>("/minerals");
  const checked_on = FIRST.checked_on, today = new Date().toISOString().slice(0, 10);
  return { checked_on, minerals: FIRST.minerals.map((m) => ({ ...m, checked_on })), rules: FIRST.rules.filter((r) => r.check_again_on >= today).map((r) => ({ ...r, checked_on })) };
}
