import { createClient } from "@supabase/supabase-js";
import * as SecureStore from "expo-secure-store";
import { AppState, Platform } from "react-native";
import { SUPABASE_KEY, SUPABASE_URL } from "./env";

/** The phone's keychain keeps small values only, so a session is split into parts. Nothing is written to ordinary storage. */
const SIZE = 1800, options = { keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY };
const safe = (k: string) => k.replace(/[^\w.-]/g, "_");
const keychain = {
  async getItem(key: string) {
    const k = safe(key), n = Number(await SecureStore.getItemAsync(k, options) ?? 0);
    if (!n) return null;
    const parts = await Promise.all(Array.from({ length: n }, (_, i) => SecureStore.getItemAsync(`${k}.${i}`, options)));
    return parts.some((p) => p === null) ? null : parts.join("");
  },
  async setItem(key: string, value: string) {
    const k = safe(key), old = Number(await SecureStore.getItemAsync(k, options) ?? 0), n = Math.ceil(value.length / SIZE);
    for (let i = 0; i < n; i++) await SecureStore.setItemAsync(`${k}.${i}`, value.slice(i * SIZE, (i + 1) * SIZE), options);
    await SecureStore.setItemAsync(k, String(n), options);
    for (let i = n; i < old; i++) await SecureStore.deleteItemAsync(`${k}.${i}`, options);
  },
  async removeItem(key: string) {
    const k = safe(key), n = Number(await SecureStore.getItemAsync(k, options) ?? 0);
    await SecureStore.deleteItemAsync(k, options);
    for (let i = 0; i < n; i++) await SecureStore.deleteItemAsync(`${k}.${i}`, options);
  },
};
// Normal builds leave this branch out, and the demo records with it.
// eslint-disable-next-line @typescript-eslint/no-require-imports
export const demo: typeof import("./demo") | null = process.env.EXPO_PUBLIC_DEMO === "1" ? require("./demo") : null;
export const supabase = demo ? demo.demoSupabase as unknown as ReturnType<typeof createClient> : createClient(SUPABASE_URL, SUPABASE_KEY || "missing-key", { auth: { ...(Platform.OS === "web" ? {} : { storage: keychain }), autoRefreshToken: true, persistSession: true, detectSessionInUrl: false, flowType: "pkce" } });
if (Platform.OS !== "web") AppState.addEventListener("change", (s) => { if (s === "active") supabase.auth.startAutoRefresh(); else supabase.auth.stopAutoRefresh(); });
