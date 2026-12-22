/** One small client for the website and the phone app. */
// The API returns plain records. Screens read them by name, so they stay loosely typed here.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Row = Record<string, any>;
export type PageOf<T = Row> = { more?: boolean; items: T[]; total: number; page: number; size: number };

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public fields: Record<string, string> = {}, public requestId?: string) {
    super(message);
  }
}

export type ApiOptions = { method?: string; body?: unknown; headers?: Record<string, string>; signal?: AbortSignal; init?: RequestInit };

const OFFLINE = "We could not reach Afrivexis. Check your connection and try again.";

export function makeApi(base: string, token: () => Promise<string | null>) {
  return async function api<T = Row>(path: string, { method = "GET", body, headers = {}, signal, init }: ApiOptions = {}): Promise<T> {
    const t = await token();
    const form = typeof FormData !== "undefined" && body instanceof FormData;
    let r: Response;
    try {
      r = await fetch(`${base}/api/v1${path}`, {
        ...init, method, signal,
        headers: { ...(t ? { authorization: `Bearer ${t}` } : {}), ...(body && !form ? { "content-type": "application/json" } : {}), ...headers },
        body: form ? (body as FormData) : body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (e) {
      if (signal?.aborted) throw e;
      throw new ApiError(0, "offline", OFFLINE);
    }
    const data = await r.json().catch(() => null);
    if (!r.ok) {
      const e = data?.error ?? {};
      throw new ApiError(r.status, e.code ?? "error", e.message ?? "Something went wrong. Please try again.", e.fields ?? {}, e.request_id);
    }
    return data as T;
  };
}
export type Api = ReturnType<typeof makeApi>;

/** Builds a query string and leaves out empty values. */
export function query(params: Record<string, unknown>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    for (const x of Array.isArray(v) ? v : [v]) if (x !== undefined && x !== null && x !== "" && x !== false) q.append(k, String(x));
  }
  const s = q.toString();
  return s ? `?${s}` : "";
}
