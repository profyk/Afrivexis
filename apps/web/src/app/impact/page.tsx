import type { Metadata } from "next";
import { Journey } from "@/components/impact";
export const metadata: Metadata = { title: "From idea to business in ten steps", description: "Free steps, lessons and tools to go from an idea to a first sale.", alternates: { canonical: "/impact" } };
export default function Page() { return <Journey />; }
