const live = process.env.NODE_ENV === "production", vercel = process.env.NEXT_PUBLIC_VERCEL_PROJECT_PRODUCTION_URL;
/** False while the website is online without its backend. Pages that need live information then say so, and search engines stay away. */
export const CONNECTED = !live || !!(process.env.NEXT_PUBLIC_API_URL && process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_KEY);
export const INDEX = CONNECTED && process.env.NEXT_PUBLIC_INDEX !== "off";
export const SITE = process.env.NEXT_PUBLIC_SITE_URL || (vercel ? `https://${vercel}` : "http://localhost:3000");
// A live website never looks for a server on the visitor's own device. Names that end in .invalid lead nowhere.
export const API = process.env.NEXT_PUBLIC_API_URL || (live ? "https://api.invalid" : "http://localhost:8000");
export const SUPABASE_URL = process.env.NEXT_PUBLIC_SUPABASE_URL || (live ? "https://sign-in.invalid" : "http://127.0.0.1:54321");
export const SUPABASE_KEY = process.env.NEXT_PUBLIC_SUPABASE_KEY || (live ? "not-set" : "");
