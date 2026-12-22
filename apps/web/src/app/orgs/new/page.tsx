import type { Metadata } from "next";
import { NewOrg } from "@/components/org";
export const metadata: Metadata = { title: "Add an organisation", robots: { index: false } };
export default function Page() { return <NewOrg />; }
