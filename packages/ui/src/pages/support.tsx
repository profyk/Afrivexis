import type { Metadata } from "next";
import { HelpPage } from "../support";
export const metadata: Metadata = { title: "Talk to us", description: "Ask the Afrivexis team a question and follow the answer." };
export default function Page() { return <HelpPage />; }
