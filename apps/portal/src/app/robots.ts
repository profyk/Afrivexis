import type { MetadataRoute } from "next";
/** Search engines stay out. The public pages are on the website. */
export default function robots(): MetadataRoute.Robots { return { rules: { userAgent: "*", disallow: "/" } }; }
