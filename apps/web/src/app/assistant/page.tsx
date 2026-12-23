import type { Metadata } from "next";
import { Assistant } from "@/components/assistant";
import { PageHead } from "@afrivexis/ui/ui";
export const metadata: Metadata = { title: "Research assistant", robots: { index: false } };
export default function Page() { return <div className="wrap max-w-3xl py-8"><PageHead title="Research assistant" intro="It answers only from listings, guides and lessons on Afrivexis, and shows you each source. It can be wrong, so open the source before you act." /><Assistant /></div>; }
