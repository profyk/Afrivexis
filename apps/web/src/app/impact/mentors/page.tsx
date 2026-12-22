import type { Metadata } from "next";
import { Mentors } from "@/components/impact";
export const metadata: Metadata = { title: "Mentors", robots: { index: false } };
export default function Page() { return <Mentors />; }
