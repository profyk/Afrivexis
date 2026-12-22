import type { Metadata } from "next";
import { Ideas } from "@/components/impact";
export const metadata: Metadata = { title: "Business ideas", robots: { index: false } };
export default function Page() { return <Ideas />; }
