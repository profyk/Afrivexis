import type { Metadata } from "next";
import { Welcome } from "../auth";
import { site } from "../lib/server";
export const metadata: Metadata = { title: "Welcome", robots: { index: false } };
export default async function Page() { return <Welcome fields={(await site()).fields} />; }
