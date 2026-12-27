import { ADMIN, COMPANY, PORTAL, SITE } from "./env";

/** Four apps, each with its own address: the customer platform (site), the admin panel for staff, the merchant portal, and the company website. */
export type Place = "site" | "admin" | "portal" | "company";
/** Open to everyone and to search engines. */
export const isPublic = (place: Place) => place === "site" || place === "company";
export const BASE: Record<Place, string> = { site: SITE, admin: ADMIN, portal: PORTAL, company: COMPANY };
/** The first page after signing in at each address. */
export const START: Record<Place, string> = { site: "/account", admin: "/admin", portal: "/portal", company: "/" };

const STAFF = /^\/admin(\/|$)/, WORK = /^\/(portal|orgs|rfqs|investment\/mine)(\/|$)/;
/** Pages about Afrivexis itself. Old links to them on the platform lead to the company website. */
const ABOUT = /^\/(about|solutions|africa|investors|partners|offices|governments|institutions|sell-to-africa|p)(\/|$)/;
/** Pages an app has besides its own, so people can sign in and finish their work without leaving it. Each one needs a file in that app. */
const ALSO: Record<Place, RegExp> = {
  site: /^\//,
  company: /^\/($|(api|contact)(\/|$))/,
  admin: /^\/(sign-in|reset-password|auth|account\/security|join|recover|soon)(\/|$)/,
  portal: /^\/(api|sign-in|sign-up|reset-password|auth|invitations|welcome|recover|support|soon|account|messages|people|opportunities|companies|products|transport|mining-oil-gas|farmers|investment|sectors|events)(\/|$)/,
};
/** Where someone joins to post or invest: always the portal, and then on to the form for their business. */
export const joinAs = (category?: string) => `${PORTAL}/sign-up?next=${encodeURIComponent(`/orgs/new${category ? `?as=${category}` : ""}`)}`;
/** The address a page belongs to, for someone who is at `place` now. */
export function owner(path: string, place: Place): Place {
  if (!ADMIN || !PORTAL) return place; // a preview does not know the other two addresses
  const p = path.split(/[?#]/)[0];
  if (ABOUT.test(p)) return COMPANY ? "company" : place;
  return STAFF.test(p) ? "admin" : WORK.test(p) ? "portal" : ALSO[place].test(p) ? place : "site";
}
/** The path itself, or the full web address when the page lives at another of our addresses. */
export const address = (path: string, place: Place) => { const to = path.startsWith("/") ? owner(path, place) : place; return to === place ? path : BASE[to] + path; };
