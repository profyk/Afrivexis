import type { Metadata, Viewport } from "next";
import { Lexend } from "next/font/google";
import type { ReactNode } from "react";
import { AppProvider } from "./client";
import { LegalGate } from "./legal-gate";
import { Notices } from "./notices";
import { ServiceWorker } from "./service-worker";
import { HelpChat } from "./support";
import type { Place } from "./lib/places";
import { CONNECTED, INDEX, SITE } from "./lib/env";
import { choices, meta, site, words } from "./lib/server";

const lexend = Lexend({ subsets: ["latin", "latin-ext"], variable: "--font-lexend", display: "swap", weight: ["500", "600"] });

export async function generateMetadata(): Promise<Metadata> {
  const { fields: f } = await site();
  const title = f["seo.title"] || "Afrivexis: Connecting Africa to Opportunity", description = f["seo.description"] || "Tenders, funding, buyers and suppliers in Africa.";
  return { metadataBase: new URL(SITE), title: { default: title, template: "%s | Afrivexis" }, description, applicationName: "Afrivexis", icons: { icon: [{ url: "/favicon.ico" }, { url: "/icon-192.png", sizes: "192x192" }], apple: "/apple-icon.png" },
    openGraph: { siteName: "Afrivexis", type: "website", locale: "en_ZA", title, description, images: [{ url: "/brand/share.png", width: 1200, height: 630, alt: "Afrivexis. Connecting Africa to Opportunity" }] }, twitter: { card: "summary_large_image" }, robots: INDEX ? undefined : { index: false, follow: false } };
}
export const viewport: Viewport = { themeColor: "#06225a", width: "device-width", initialScale: 1 };

/** The frame around every page. The website, the admin panel and the merchant portal each bring their own header and footer. */
export async function Shell({ place, header, footer, children }: { place: Place; header: ReactNode; footer: ReactNode; children: ReactNode }) {
  const [s, m, { lang, draft, fixes, t }, { low, theme }] = await Promise.all([site(), meta(), words(), choices()]);
  return <html lang={lang} data-place={place} data-theme={theme} className={low ? undefined : lexend.variable}><body data-low={low ? "1" : undefined} className="flex min-h-dvh flex-col">
    <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:bg-surface focus:p-3">Skip to the main content</a>
    <AppProvider place={place} meta={m} lang={lang} fixes={fixes} low={low}>
      {header}
      {!CONNECTED && <p className="bg-sun px-4 py-1.5 text-center text-[.925rem]">Early preview. Search, sign-in and live information are not switched on yet.</p>}
      <Notices items={s.notices} />
      {draft && lang !== "en" && <p className="bg-sun px-4 py-1.5 text-center text-[.925rem]">{t("lang.draft")}</p>}
      <main id="main" className="grow"><LegalGate>{children}</LegalGate></main>
      {footer}
      {place !== "admin" && <><HelpChat /><ServiceWorker /></>}
    </AppProvider>
  </body></html>;
}
