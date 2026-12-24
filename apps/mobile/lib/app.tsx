import AsyncStorage from "@react-native-async-storage/async-storage";
import { getLocales } from "expo-localization";
import { router, useFocusEffect, usePathname } from "expo-router";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { ApiError, BUILT_IN, makeApi, translator, type Api, type ApiOptions, type Row, type T } from "@afrivexis/shared";
import { API } from "./env";
import { forget } from "./phone";
import { demo, supabase } from "./supabase";

type Ctx = { api: Api; me: Row | null; signedIn: boolean | null; meta: Row; t: T; lang: string; setLang: (c: string) => void; reloadMe: () => Promise<void>; say: (text: string, bad?: boolean) => void; toast: { text: string; bad?: boolean } | null; asking: ((ok: boolean) => void) | null; answered: (ok: boolean) => void };
const Context = createContext<Ctx | null>(null);
export const useApp = () => { const c = useContext(Context); if (!c) throw new Error("App provider is missing"); return c; };
const EMPTY: Row = { countries: [], regions: [], sectors: [], features: {}, legal_versions: {} };

export function AppProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Row | null>(null), [signedIn, setSignedIn] = useState<boolean | null>(null), [meta, setMeta] = useState<Row>(EMPTY);
  const [toast, setToast] = useState<Ctx["toast"]>(null), [asking, setAsking] = useState<Ctx["asking"]>(null), [lang, setLangState] = useState("en"), [fixes, setFixes] = useState<Record<string, string>>({});
  const api = useMemo(() => {
    const plain = demo ? demo.demoApi as Api : makeApi(API, async () => (await supabase.auth.getSession()).data.session?.access_token ?? null);
    // Sensitive actions ask for the password or code again, then carry on by themselves.
    return (async (path: string, options?: ApiOptions) => {
      try { return await plain(path, options); } catch (e) {
        if (!(e instanceof ApiError) || e.code !== "confirm_sign_in") throw e;
        if (!await new Promise<boolean>((done) => setAsking(() => done))) throw e;
        return plain(path, options);
      }
    }) as Api;
  }, []);
  const say = useCallback((text: string, bad?: boolean) => setToast({ text, bad }), []);
  useEffect(() => demo?.onDemoNote(say), [say]);
  const answered = useCallback((ok: boolean) => { asking?.(ok); setAsking(null); }, [asking]);
  const loadMeta = useCallback(async () => {
    try { const m = await api("/meta"); setMeta(m); AsyncStorage.setItem("meta", JSON.stringify(m)); } catch { const old = await AsyncStorage.getItem("meta"); if (old) setMeta(JSON.parse(old)); }
  }, [api]);
  const path = usePathname(), at = useRef(path);
  useEffect(() => { at.current = path; }, [path]);
  const reloadMe = useCallback(async () => {
    try { setMe(await api("/me")); } catch (e) {
      const code = e instanceof ApiError ? e.code : ""; setMe(null);
      if (code === "finish_sign_up") router.replace("/welcome");
      if (code === "two_step_required" && at.current !== "/sign-in") router.push("/sign-in"); // the password was given, the code not yet
      if (code === "sign_in_required") await supabase.auth.signOut({ scope: "local" }); // ended from another device
    }
  }, [api]);
  const setLang = useCallback((c: string) => {
    setLangState(c); AsyncStorage.setItem("lang", c);
    if (c !== "en") api(`/languages/${c}`).then((l) => setFixes(l.strings), () => setFixes({})); else setFixes({});
  }, [api]);
  useEffect(() => {
    void Promise.resolve().then(loadMeta);
    AsyncStorage.getItem("lang").then((c) => { const phone = getLocales()[0]?.languageCode ?? "en"; setLang(c ?? (BUILT_IN[phone] ? phone : "en")); });
    const { data } = supabase.auth.onAuthStateChange((event, session) => {
      setSignedIn(!!session);
      if (!session) setMe(null); else if (["INITIAL_SESSION", "SIGNED_IN", "MFA_CHALLENGE_VERIFIED", "USER_UPDATED"].includes(event)) setTimeout(reloadMe, 0);
    });
    return () => data.subscription.unsubscribe();
  }, [loadMeta, reloadMe, setLang]);
  useEffect(() => { if (!toast) return; const x = setTimeout(() => setToast(null), toast.bad ? 8000 : 4000); return () => clearTimeout(x); }, [toast]);
  const t = useMemo(() => translator(lang, fixes), [lang, fixes]);
  const value = useMemo(() => ({ api, me, signedIn, meta, t, lang, setLang, reloadMe, say, toast, asking, answered }), [api, me, signedIn, meta, t, lang, setLang, reloadMe, say, toast, asking, answered]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

/** Loads one address, and again when someone comes back to the screen, because another screen may have changed it. Pages already seen still open without a connection, and say that they are saved copies. */
export function useLoad<T = Row>(path: string | null, keep = false, onReturn = true) {
  const { api, signedIn } = useApp();
  const [s, set] = useState<{ path: string | null; data?: T; error?: ApiError; old?: boolean; run?: string }>({ path: null }), [turn, setTurn] = useState(0), [visit, setVisit] = useState(0), left = useRef(false), run = `${path} ${turn} ${signedIn}`;
  useFocusEffect(useCallback(() => { if (left.current && onReturn) setVisit((x) => x + 1); left.current = false; return () => { left.current = true; }; }, [onReturn]));
  useEffect(() => {
    if (!path || signedIn === null) return;
    const c = new AbortController();
    api<T>(path, { signal: c.signal }).then((data) => { set({ path, data, run }); if (keep) AsyncStorage.setItem(`page:${path}`, JSON.stringify(data)); }, async (error) => {
      if (c.signal.aborted) return;
      const saved = keep && error.code === "offline" ? await AsyncStorage.getItem(`page:${path}`) : null;
      set((o) => saved ? { path, data: JSON.parse(saved), old: true, run } : { path, data: o.path === path ? o.data : undefined, error, run });
    });
    return () => c.abort();
  }, [api, path, signedIn, run, keep, visit]);
  const reload = useCallback(() => setTurn((x) => x + 1), []), here = s.path === path, busy = !!path && s.run !== run;
  return { data: here ? s.data : undefined, error: here ? s.error : undefined, old: here && !!s.old, busy, reload };
}
export function useAct() {
  const { say } = useApp(), [busy, setBusy] = useState(false);
  const act = useCallback(async (work: () => Promise<unknown>, done?: string) => {
    setBusy(true);
    try { await work(); if (done) say(done); return true; } catch (e) { say(e instanceof ApiError ? Object.values(e.fields)[0] ?? e.message : "Something went wrong. Please try again.", true); return false; } finally { setBusy(false); }
  }, [say]);
  return { act, busy };
}
/** Signing out also removes pages kept for reading offline, and stops notifications on this phone. */
export async function signOut() { const keys = (await AsyncStorage.getAllKeys()).filter((k) => k.startsWith("page:")); await AsyncStorage.multiRemove(keys); await forget(); await supabase.auth.signOut(); router.replace("/"); }
