import type { MetadataRoute } from "next";
export default function manifest(): MetadataRoute.Manifest {
  return { name: "Afrivexis merchant portal", short_name: "Merchant", description: "Post, reply and manage your business on Afrivexis", start_url: "/portal", display: "standalone", background_color: "#ffffff", theme_color: "#06225a", lang: "en", categories: ["business"],
    icons: [{ src: "/icon-192.png", sizes: "192x192", type: "image/png" }, { src: "/icon-512.png", sizes: "512x512", type: "image/png" }, { src: "/icon-maskable.png", sizes: "512x512", type: "image/png", purpose: "maskable" }] };
}
