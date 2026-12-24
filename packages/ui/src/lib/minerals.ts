import "server-only";
import type { Row } from "@afrivexis/shared";
import { need } from "./server";

export type Mineral = { slug: string; name: string; also: string; kind: string; find: string; looks: string; tell: string; uses: string[]; mined: string; careful: string; checked_on: string;
  pictures: { file: string; alt: string; from: string; url: string }[]; sources: { title: string; url: string }[]; places: { country_code: string; place: string; note: string; source_url: string }[] };
type Guide = { checked_on: string; minerals: Mineral[]; rules: Row[] };

/** The whole guide. It is small enough to read at once. */
export const guide = () => need<Guide>("/minerals");
