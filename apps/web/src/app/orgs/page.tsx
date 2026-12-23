import type { Metadata } from "next";
import { OrgList } from "@/components/org";
export const metadata: Metadata = { title: "Your merchant accounts", robots: { index: false } };
export default function Page() { return <OrgList />; }
