import "server-only";
import { cache } from "react";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { ApiError, BUILT_IN, makeApi, translator, type PageOf, type Row } from "@afrivexis/shared";
import { API, CONNECTED } from "./env";
import FIRST_WORDS from "./first-words.json"; // the wording the website starts with, until the backend serves what staff edit
import { saved } from "./saved";

const call = makeApi(process.env.API_URL ?? API, async () => null);

/** Public data only, shared by every visitor and at most a minute old. Without a backend it comes from the answers saved with the website. */
export const get = cache(async <T = Row>(path: string): Promise<T> => CONNECTED ? call<T>(path, { headers: process.env.WEB_SERVER_KEY ? { "x-web-server-key": process.env.WEB_SERVER_KEY } : {}, init: { next: { revalidate: 60 } } as RequestInit }) : saved<T>(path));

/** The page's main record. Shows the "not found" page when it does not exist or its feature is off, and "opens soon" when it can only come from a live backend. */
export async function need<T = Row>(path: string): Promise<T> {
  try { return await get<T>(path); } catch (e) {
    if (e instanceof ApiError && (e.status === 404 || e.status === 422)) notFound();
    if (e instanceof ApiError && e.code === "not_online") redirect("/soon");
    throw e;
  }
}
/** Extra content. The page still works without it. */
export async function maybe<T>(path: string, fallback: T): Promise<T> { try { return await get<T>(path); } catch { return fallback; } }
export const NONE: PageOf = { items: [], total: 0, page: 1, size: 0 };

export async function site(): Promise<Row> {
  const s = await maybe<Row>("/site", { fields: {}, notices: [], redirects: {}, legal: [], pages: [] });
  return CONNECTED ? s : { ...s, fields: { ...FIRST_WORDS, ...s.fields } }; // new wording shows at once, before the next save
}
export const meta = () => maybe<Row>("/meta", { countries: [], regions: [], sectors: [], sector_fields: [], org_roles: [], features: {}, notification_categories: {}, uploads: { enabled: false } });

export async function choices() {
  const jar = await cookies();
  const lang = jar.get("lang")?.value ?? "en";
  return { lang: BUILT_IN[lang] ? lang : "en", low: jar.get("low")?.value === "1", theme: ["light", "dark"].find((x) => x === jar.get("theme")?.value) };
}
export async function words() {
  const { lang } = await choices();
  const l = lang === "en" ? { status: "checked", strings: {} } : await maybe<Row>(`/languages/${lang}`, { status: "draft", strings: {} });
  return { t: translator(lang, l.strings), lang, draft: l.status !== "checked", fixes: l.strings as Record<string, string> };
}
