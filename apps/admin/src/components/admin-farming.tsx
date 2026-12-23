"use client";
import { PRODUCE } from "@afrivexis/shared";
import { PaperDesk } from "./admin-papers";

export const Farming = () => <PaperDesk title="Farm papers" path="/desk/farming" about={(p) => p.produce.map((k: string) => PRODUCE[k as keyof typeof PRODUCE] ?? k).join(", ")} />;
