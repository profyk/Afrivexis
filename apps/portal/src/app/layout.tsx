import type { ReactNode } from "react";
import { Shell } from "@afrivexis/ui/shell";
import { Footer } from "@/components/footer";
import { Header } from "@/components/header";
import "./globals.css";
export { generateMetadata, viewport } from "@afrivexis/ui/shell";

export default function Layout({ children }: { children: ReactNode }) {
  return <Shell place="portal" header={<Header />} footer={<Footer />}>{children}</Shell>;
}
