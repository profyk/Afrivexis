/** The app in a browser cannot get notifications. The test version acts as if it could, so people can try the screens. */
import { demo } from "./supabase";
import type { Allowed, Tapped } from "./phone";
let now: Allowed = demo ? "ask" : "none";
export const allowed = async () => now;
export const ask = async () => demo ? now = "yes" : now;
export const address = async () => ({ token: "ExponentPushToken[test-version]", platform: "android", name: "Test phone", time_zone: undefined as string | undefined });
const nothing = () => () => {};
export const onNewAddress: (f: () => void) => () => void = nothing, onArrive: (f: () => void) => () => void = nothing;
export const useTapped = (): Tapped | null => null;
export const watching = (_path: string) => {}, setUnread = (_n: number) => {}, tapDone = () => {};
export const forget = async () => {};
export const sample = async (_title: string, _body: string, _path: string) => false;
