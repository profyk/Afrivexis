import { ADMIN, PORTAL, SITE } from "./env";

/** One website, three addresses: the public site, the admin panel for staff, and the merchant portal. */
export type Place = "site" | "admin" | "portal";
export const BASE: Record<Place, string> = { site: SITE, admin: ADMIN, portal: PORTAL };
/** The first page after signing in at each address. */
export const START: Record<Place, string> = { site: "/account", admin: "/admin", portal: "/portal" };

const STAFF = /^\/admin(\/|$)/, WORK = /^\/(portal|orgs|rfqs|investment\/mine)(\/|$)/;
/** Pages an address shows besides its own, so people can sign in and finish their work without leaving it. */
const ALSO: Record<Place, RegExp> = {
  site: /^\//,
  admin: /^\/(sign-in|reset-password|auth|account\/security|soon)(\/|$)/,
  portal: /^\/(sign-in|sign-up|reset-password|auth|invitations|welcome|soon|account|messages|people|opportunities|companies|investment|sectors|events)(\/|$)/,
};
const host = (u: string) => u && new URL(u).host;
export const placeOf = (h: string | null): Place => h && h === host(ADMIN) ? "admin" : h && h === host(PORTAL) ? "portal" : "site";
/** The address a page belongs to, for someone who is at `place` now. */
export function owner(path: string, place: Place): Place {
  if (!ADMIN || !PORTAL) return place; // a preview has one address, so every page opens there
  const p = path.split(/[?#]/)[0];
  return STAFF.test(p) ? "admin" : WORK.test(p) ? "portal" : ALSO[place].test(p) ? place : "site";
}
/** The path itself, or the full web address when the page lives at another of our addresses. */
export const address = (path: string, place: Place) => { const to = path.startsWith("/") ? owner(path, place) : place; return to === place ? path : BASE[to] + path; };
