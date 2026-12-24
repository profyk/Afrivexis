import AsyncStorage from "@react-native-async-storage/async-storage";
import { router, useNavigationContainerRef, usePathname } from "expo-router";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { AppState } from "react-native";
import { ApiError, type Row } from "@afrivexis/shared";
import { useApp } from "./app";
import * as phone from "./phone";
import { demo } from "./supabase";
import { go } from "./ui";

/** What this person chose on this phone. Older Android phones allow notifications without asking, so we never go by that alone. */
type Choice = "on" | "off" | "later" | null;
type Ctx = { allowed: phone.Allowed; choice: Choice; device: Row | null; ready: boolean; turnOn: () => Promise<void>; turnOff: () => Promise<void>; later: () => Promise<void>; setQuiet: (on: boolean) => Promise<void>; test: () => Promise<string> };
const Context = createContext<Ctx | null>(null);
export const usePush = () => { const c = useContext(Context); if (!c) throw new Error("Push provider is missing"); return c; };

export function PushProvider({ children }: { children: ReactNode }) {
  const { api, me, meta, signedIn, reloadMe } = useApp(), id: string | undefined = me?.id, on = !!meta.features.push, path = usePathname(), nav = useNavigationContainerRef();
  const [allowed, setAllowed] = useState<phone.Allowed>("none"), [kept, setKept] = useState<{ id?: string; choice: Choice }>({ choice: null }), [device, setDevice] = useState<Row | null>(null);
  const ready = on && !!id && kept.id === id, choice = ready ? kept.choice : null;
  const keep = useCallback(async (c: Choice) => { if (!id) return; await AsyncStorage.setItem(`push:${id}`, c ?? ""); setKept({ id, choice: c }); }, [id]);
  const register = useCallback(async () => setDevice(await api("/me/push", { method: "PUT", body: await phone.address() })), [api]);

  useEffect(() => { // the person may change it in the phone's settings and come back
    const look = () => { void phone.allowed().then(setAllowed, () => {}); };
    look();
    const s = AppState.addEventListener("change", (x) => { if (x === "active") look(); });
    return () => s.remove();
  }, []);
  useEffect(() => { if (id) void AsyncStorage.getItem(`push:${id}`).then((c) => setKept({ id, choice: (c || null) as Choice })); }, [id]);
  // Each start tells the server that this phone still counts, and its newest address.
  useEffect(() => {
    if (choice !== "on" || allowed !== "yes") return;
    const again = () => { register().catch(() => {}); }; // no connection: the next start tries again
    again();
    return phone.onNewAddress(again);
  }, [choice, allowed, register]);
  useEffect(() => phone.onArrive(() => { void reloadMe(); }), [reloadMe]);
  useEffect(() => { phone.watching(path); }, [path]);
  const unread: number | undefined = me?.unread;
  useEffect(() => { if (unread !== undefined) phone.setUnread(unread); }, [unread]);

  const tapped = phone.useTapped(), last = useRef("");
  useEffect(() => {
    if (!tapped || signedIn === null || last.current === tapped.id || !nav.isReady()) return;
    last.current = tapped.id; phone.tapDone();
    if (!signedIn) return router.push("/sign-in");
    if (/^\/(?![/\\])/.test(tapped.path)) go(tapped.path); // only places inside Afrivexis
    if (tapped.notice) api("/me/notifications/read", { method: "POST", body: { ids: [tapped.notice] } }).then(reloadMe, () => {});
  }, [tapped, signedIn, nav, api, reloadMe, path]);

  const value = useMemo<Ctx>(() => ({
    allowed, choice, ready, device: choice === "on" && allowed === "yes" ? device : null,
    turnOn: async () => {
      const a = await phone.ask(); setAllowed(a);
      if (a !== "yes") throw new ApiError(400, "blocked", "Your phone does not allow it yet. You can change that in the phone’s settings.");
      try { await register(); } catch (e) { throw e instanceof ApiError ? e : new ApiError(400, "phone", "Your phone could not switch this on. Check your connection and try again."); }
      await keep("on");
    },
    turnOff: async () => { if (device) await api(`/me/push/${device.id}`, { method: "DELETE" }).catch((e) => { if (!(e instanceof ApiError) || e.status !== 404) throw e; }); setDevice(null); await keep("off"); },
    later: () => keep("later"),
    setQuiet: async (quiet) => { if (!device) return; await api(`/me/push/${device.id}`, { method: "PATCH", body: { quiet } }); setDevice({ ...device, quiet }); },
    test: async () => {
      if (demo) return await phone.sample("New matching opportunities", "3 new for “Road works in Gauteng”", "/opportunities") ? "Sent. Look at the top of your phone." : "On a real phone, a notification would appear now.";
      await api("/me/push/test", { method: "POST" }); return "Sent. It arrives within a minute.";
    },
  }), [allowed, choice, ready, device, register, keep, api]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
