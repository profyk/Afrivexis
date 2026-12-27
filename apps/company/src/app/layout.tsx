import type { Metadata } from "next";
import type { ReactNode } from "react";
import { COMPANY, SITE } from "@afrivexis/ui/lib/env";
import { site } from "@afrivexis/ui/lib/server";
import { generateMetadata as shared, Shell } from "@afrivexis/ui/shell";
import { Footer } from "@/components/footer";
import { Header } from "@/components/header";
import "./globals.css";
export { viewport } from "@afrivexis/ui/shell";

export async function generateMetadata(): Promise<Metadata> {
  const [base, { fields: f }] = await Promise.all([shared(), site()]);
  const title = f["corporate.seo_title"], description = f["corporate.seo_description"];
  return {
    ...base,
    metadataBase: new URL(COMPANY || SITE),
    title: { default: title, template: "%s | Afrivexis" },
    description,
    openGraph: { ...base.openGraph, title, description },
  };
}

export default function Layout({ children }: { children: ReactNode }) {
  return <Shell place="company" header={<Header />} footer={<Footer />}>{children}</Shell>;
}
