import type { Metadata } from "next";
import { People } from "../social";
export const metadata: Metadata = { title: "People", robots: { index: false } };
export default function Page() { return <People />; }
