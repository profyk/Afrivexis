import type { Metadata } from "next";
import { Groups } from "@/components/social";
export const metadata: Metadata = { title: "Groups", description: "Ask questions and share what works with people in your field.", alternates: { canonical: "/groups" } };
export default function Page() { return <Groups />; }
