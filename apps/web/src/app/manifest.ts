import type { MetadataRoute } from "next";
export default function manifest(): MetadataRoute.Manifest {
  return { name: "Afrivexis", short_name: "Afrivexis", description: "Connecting Africa to Opportunity", start_url: "/", display: "standalone", background_color: "#ffffff", theme_color: "#06225a", lang: "en", categories: ["business", "education"],
    icons: [{ src: "/icon-192.png", sizes: "192x192", type: "image/png" }, { src: "/icon-512.png", sizes: "512x512", type: "image/png" }, { src: "/icon-maskable.png", sizes: "512x512", type: "image/png", purpose: "maskable" }],
    shortcuts: [{ name: "Find opportunities", url: "/opportunities" }, { name: "Start here", url: "/start" }] };
}
