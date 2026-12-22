import "server-only";
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const xml = (tag: string, item: string, rows: { url: string; changed?: string | null }[]) => new Response(`<?xml version="1.0" encoding="UTF-8"?>\n<${tag} xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${rows.map((r) => `<${item}><loc>${esc(r.url)}</loc>${r.changed ? `<lastmod>${esc(new Date(r.changed).toISOString())}</lastmod>` : ""}</${item}>`).join("\n")}</${tag}>`, { headers: { "content-type": "application/xml; charset=utf-8", "cache-control": "public, s-maxage=3600, stale-while-revalidate=86400" } });
export const index = (urls: string[]) => xml("sitemapindex", "sitemap", urls.map((url) => ({ url })));
export const pages = (rows: { url: string; changed?: string | null }[]) => xml("urlset", "url", rows);
