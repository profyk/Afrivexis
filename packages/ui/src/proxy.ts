import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { API, CONNECTED, SUPABASE_KEY, SUPABASE_URL } from "./lib/env";
import { BASE, isPublic, owner, START, type Place } from "./lib/places";

const PRIVATE = /^\/(account|orgs|messages|admin|saved|notifications|welcome|rfqs\/|impact\/(journey|ideas|skills|results)|investment\/mine|people|credit\/(new|mine))/;
/** Pages that only work with the backend. Everything else opens from the saved answers. */
const NEEDS_BACKEND = /^\/(reset-password|delete-account|invitations|join|recover|support|auth|assistant|groups\/.+|impact\/mentors|results)(\/|$)/;
const redirects: { at: number; map: Record<string, string> } = { at: 0, map: {} };

/** Redirects that staff add in the admin panel, refreshed each minute. */
async function redirectFor(path: string) {
  if (CONNECTED && Date.now() - redirects.at > 60_000) {
    redirects.at = Date.now();
    try {
      const r = await fetch(`${process.env.API_URL ?? API}/api/v1/site`, { headers: process.env.WEB_SERVER_KEY ? { "x-web-server-key": process.env.WEB_SERVER_KEY } : {}, signal: AbortSignal.timeout(2000) });
      if (r.ok) redirects.map = (await r.json()).redirects ?? {};
    } catch { /* keep the last known list */ }
  }
  return redirects.map[path];
}

/** Runs before every page of an app: sends people to the right address, asks them to sign in, and sets the security rules. */
export const makeProxy = (place: Place) => async function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl, here = place === "site" ? request.url : BASE[place] || request.url;
  if (!isPublic(place) && pathname === "/") return NextResponse.redirect(new URL(START[place], here));
  const at = owner(pathname, place);
  if (at !== place) {
    // The other app has not taken over its address yet, so sending people there would bring them straight back.
    if (new URL(BASE[at]).host === request.headers.get("host")) return new NextResponse("This address is not ready yet.", { status: 503 });
    return NextResponse.redirect(BASE[at] + pathname + search);
  }
  // The pages to sign in and join can already be seen, with their form switched off.
  if (!CONNECTED && !isPublic(place) && PRIVATE.test(START[place]) && pathname === START[place]) return NextResponse.redirect(new URL("/sign-in", here));
  if (!CONNECTED && !/^\/sign-(in|up)$/.test(pathname) && (PRIVATE.test(pathname) || NEEDS_BACKEND.test(pathname))) return NextResponse.redirect(new URL(`/soon?for=${pathname.split("/")[1]}`, here));
  const to = isPublic(place) && await redirectFor(pathname);
  if (to) return NextResponse.redirect(new URL(to, here), 308);

  // Every page gets its own code, so only our scripts can run. Videos play in a frame from their own site, and only the portal sends video files.
  const nonce = btoa(crypto.randomUUID()), dev = process.env.NODE_ENV === "development";
  const origin = (u: string) => new URL(u).origin;
  const csp = [`default-src 'self'`, `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${dev ? " 'unsafe-eval'" : ""}`, `style-src 'self' 'unsafe-inline'`, `img-src 'self' data: blob: ${origin(SUPABASE_URL)}`, `media-src 'self' blob:`, `frame-src https://www.youtube-nocookie.com https://player.vimeo.com https://player.mux.com`, `font-src 'self'`,
    `connect-src 'self' ${API && origin(API)} ${origin(SUPABASE_URL)}${place === "portal" ? " https://*.mux.com" : ""}${dev ? " ws:" : ""}`, `object-src 'none'`, `base-uri 'none'`, `form-action 'self'`, `frame-ancestors 'none'`, `worker-src 'self'`, `manifest-src 'self'`].join("; ");
  const headers = new Headers(request.headers);
  headers.set("x-nonce", nonce); headers.set("content-security-policy", csp);
  let response = NextResponse.next({ request: { headers } });

  if (request.cookies.getAll().some((c) => c.name.startsWith("sb-"))) {
    const auth = createServerClient(SUPABASE_URL, SUPABASE_KEY, { cookies: {
      getAll: () => request.cookies.getAll(),
      setAll: (list) => { list.forEach(({ name, value }) => request.cookies.set(name, value)); headers.set("cookie", request.cookies.toString()); response = NextResponse.next({ request: { headers } }); list.forEach(({ name, value, options }) => response.cookies.set(name, value, options)); },
    } });
    const { data } = await auth.auth.getClaims();
    if (data?.claims && place === "site" && pathname === "/") return NextResponse.redirect(new URL(START.site, here)); // the front page is for visitors
    if (!data?.claims && PRIVATE.test(pathname)) return signIn(here, pathname + search);
  } else if (PRIVATE.test(pathname)) return signIn(here, pathname + search);

  response.headers.set("content-security-policy", csp);
  if (!isPublic(place)) response.headers.set("x-robots-tag", "noindex");
  if (PRIVATE.test(pathname)) { response.headers.set("x-robots-tag", "noindex"); response.headers.set("cache-control", "private, no-store"); }
  return response;
};
const signIn = (here: string, next: string) => NextResponse.redirect(new URL(`/sign-in?next=${encodeURIComponent(next)}`, here));
