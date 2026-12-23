"use client";
import { CARRIERS, PAPER_WHEN } from "@afrivexis/shared";
import { PaperDesk } from "./admin-papers";

export const Transport = () => <PaperDesk title="Transport papers" path="/desk/transport" about={(p) => [CARRIERS[p.mode as keyof typeof CARRIERS], PAPER_WHEN[p.needed_for]].filter(Boolean).join(", ")} />;
