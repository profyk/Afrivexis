import type { Metadata } from "next";
import { OrgList } from "@/components/org";
export const metadata: Metadata = { title: "Your organisations", robots: { index: false } };
export default function Page() { return <OrgList />; }
