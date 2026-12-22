import type { Metadata } from "next";
import { Skills } from "@/components/impact";
export const metadata: Metadata = { title: "Skills profile", robots: { index: false } };
export default function Page() { return <Skills />; }
