import { makeProxy } from "@afrivexis/ui/proxy";

export const proxy = makeProxy("site");
export const config = { matcher: [{ source: "/((?!_next/|brand/|icon-|apple-icon|favicon|manifest|sw\\.js|robots|sitemap|offline).*)" }] };
