const live = process.env.NODE_ENV === "production", vercel = process.env.NEXT_PUBLIC_VERCEL_PROJECT_PRODUCTION_URL;
/** False while the website is online without its backend. It then shows the public pages saved with it (lib/saved.ts), says so where an account is needed, and search engines stay away. */
export const CONNECTED = !live || !!(process.env.NEXT_PUBLIC_API_URL && process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_KEY);
export const INDEX = CONNECTED && process.env.NEXT_PUBLIC_INDEX !== "off";
/** The customer platform, where people search, learn and keep their account: app.example.com. All four apps know it. On Vercel each can work it out from its own address, until they have a domain: then set NEXT_PUBLIC_SITE_URL in all four. */
export const SITE = process.env.NEXT_PUBLIC_SITE_URL || (vercel ? `https://${vercel.replace(/-(admin|portal|company)\.vercel\.app$/, ".vercel.app").replace(/^(admin|portal)\./, "")}` : "http://localhost:3000");
/** The admin panel and the merchant portal have their own addresses. Unless they are set, they follow from the website's: admin.example.com, or example-admin.vercel.app. On your own computer each has its own port. */
const alone = live && (process.env.NEXT_PUBLIC_VERCEL_ENV === "preview" || !(process.env.NEXT_PUBLIC_SITE_URL || vercel));
function sister(name: string, port: string) {
  if (alone) return "";
  const u = new URL(SITE);
  u.host = u.host.endsWith(".vercel.app") ? u.host.replace(".vercel.app", `-${name}.vercel.app`) : `${name}.${u.host.replace(/^(www|app)\./, "")}`;
  if (u.hostname.endsWith("localhost")) u.port = port;
  return u.origin;
}
export const ADMIN = process.env.NEXT_PUBLIC_ADMIN_URL || sister("admin", "3001");
export const PORTAL = process.env.NEXT_PUBLIC_PORTAL_URL || sister("portal", "3002");
/** The company website: example.com when the platform is app.example.com. Empty when we cannot tell, and then its links stay where they are. */
function company() {
  const { protocol, host } = new URL(SITE);
  return host.startsWith("app.") ? `${protocol}//${host.slice(4)}` : host.endsWith(".vercel.app") || host.includes("localhost") ? sister("company", "3003") : "";
}
export const COMPANY = process.env.NEXT_PUBLIC_COMPANY_URL || (alone ? "" : company());
// A live website never looks for a server on the visitor's own device. Without a backend it asks its own address, where saved-api.ts answers. Names that end in .invalid lead nowhere.
export const API = process.env.NEXT_PUBLIC_API_URL || (live ? "" : "http://localhost:8000");
export const SUPABASE_URL = process.env.NEXT_PUBLIC_SUPABASE_URL || (live ? "https://sign-in.invalid" : "http://127.0.0.1:54321");
export const SUPABASE_KEY = process.env.NEXT_PUBLIC_SUPABASE_KEY || (live ? "not-set" : "");
