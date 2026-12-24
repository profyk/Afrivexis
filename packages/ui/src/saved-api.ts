import { ApiError } from "@afrivexis/shared";
import { CONNECTED } from "./lib/env";
import { later, saved } from "./lib/saved";

/** Answers our own pages while the backend is not online, in the backend's own form. With a backend it is never asked. */
const problem = (e: ApiError) => Response.json({ error: { code: e.code, message: e.message } }, { status: e.status });
export function GET(request: Request) {
  if (CONNECTED) return new Response(null, { status: 404 });
  const u = new URL(request.url);
  try { return Response.json(saved(u.pathname.replace(/^\/api\/v1/, "") + u.search)); } catch (e) { return problem(e instanceof ApiError ? e : later()); }
}
export const POST = () => CONNECTED ? new Response(null, { status: 404 }) : problem(later());
export { POST as DELETE, POST as PATCH, POST as PUT };
