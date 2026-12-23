const live = process.env.NODE_ENV === "production", vercel = process.env.NEXT_PUBLIC_VERCEL_PROJECT_PRODUCTION_URL;
/** False while the website is online without its backend. Pages that need live information then say so, and search engines stay away. */
export const CONNECTED = !live || !!(process.env.NEXT_PUBLIC_API_URL && process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_KEY);
export const INDEX = CONNECTED && process.env.NEXT_PUBLIC_INDEX !== "off";
export const SITE = process.env.NEXT_PUBLIC_SITE_URL || (vercel ? `https://${vercel}` : "http://localhost:3000");
/** The admin panel and the merchant portal have their own addresses. Unless they are set, they follow from the website's: admin.example.com, or example-admin.vercel.app. */
const alone = live && (process.env.NEXT_PUBLIC_VERCEL_ENV === "preview" || !(process.env.NEXT_PUBLIC_SITE_URL || vercel));
function sister(name: string) {
  if (alone) return "";
  const u = new URL(SITE);
  u.host = u.host.endsWith(".vercel.app") ? u.host.replace(".vercel.app", `-${name}.vercel.app`) : `${name}.${u.host.replace(/^www\./, "")}`;
  return u.origin;
}
export const ADMIN = process.env.NEXT_PUBLIC_ADMIN_URL || sister("admin");
export const PORTAL = process.env.NEXT_PUBLIC_PORTAL_URL || sister("portal");
// A live website never looks for a server on the visitor's own device. Names that end in .invalid lead nowhere.
export const API = process.env.NEXT_PUBLIC_API_URL || (live ? "https://api.invalid" : "http://localhost:8000");
export const SUPABASE_URL = process.env.NEXT_PUBLIC_SUPABASE_URL || (live ? "https://sign-in.invalid" : "http://127.0.0.1:54321");
export const SUPABASE_KEY = process.env.NEXT_PUBLIC_SUPABASE_KEY || (live ? "not-set" : "");
