import type { Metadata } from "next";
import { Inbox } from "@/components/social";
export const metadata: Metadata = { title: "Messages", robots: { index: false } };
export default function Page() { return <Inbox />; }
