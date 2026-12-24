/** Everything about notifications that only a real phone can do. On the web, phone.web.ts takes its place. */
import Constants from "expo-constants";
import * as Device from "expo-device";
import { getCalendars } from "expo-localization";
import * as N from "expo-notifications";
import { AndroidImportance, IosAuthorizationStatus } from "expo-notifications";
import { Platform } from "react-native";
import { demo } from "./supabase";

export type Allowed = "yes" | "ask" | "no" | "none";
export type Tapped = { id: string; path: string; notice: string | null };

/** People can switch each kind off in the settings of an Android phone. The server sends to these names (services/api/app/push.py). */
const CHANNELS = [
  ["alerts", "Opportunities and reminders", AndroidImportance.DEFAULT],
  ["messages", "Messages and requests", AndroidImportance.HIGH],
  ["account", "Security and account", AndroidImportance.HIGH],
] as const;
// Android shows its question only after there is a channel.
const channels = async () => { if (Platform.OS === "android") for (const [id, name, importance] of CHANNELS) await N.setNotificationChannelAsync(id, { name, importance }); };

let here = "";
/** Nothing pops up about the conversation that is open on the screen. */
export const watching = (path: string) => { here = path; };
N.setNotificationHandler({ handleNotification: async (n) => { const show = !here.startsWith("/messages/") || n.request.content.data?.path !== here; return { shouldShowBanner: show, shouldShowList: show, shouldPlaySound: false, shouldSetBadge: true }; } });

const read = (p: N.NotificationPermissionsStatus): Allowed => p.granted || p.ios?.status === IosAuthorizationStatus.PROVISIONAL ? "yes" : p.canAskAgain ? "ask" : "no";
export const allowed = async (): Promise<Allowed> => Device.isDevice || demo ? read(await N.getPermissionsAsync()) : "none"; // a simulator has no address to send to
export async function ask(): Promise<Allowed> { await channels(); return read(await N.requestPermissionsAsync({ ios: { allowAlert: true, allowBadge: true, allowSound: true } })); }

/** The address of this phone at Expo. It needs a connection, and on Android the Google file in the build. */
export async function address() {
  await channels();
  const projectId = Constants.expoConfig?.extra?.eas?.projectId ?? Constants.easConfig?.projectId;
  return { token: demo ? "ExponentPushToken[test-version]" : (await N.getExpoPushTokenAsync({ projectId })).data, platform: Platform.OS, name: Device.modelName ?? "", time_zone: getCalendars()[0]?.timeZone ?? undefined };
}
export const onNewAddress = (f: () => void) => { const s = N.addPushTokenListener(f); return () => s.remove(); };
export const onArrive = (f: () => void) => { const s = N.addNotificationReceivedListener(f); return () => s.remove(); };

/** The notification that somebody pressed, also when that opened the app. */
export function useTapped(): Tapped | null {
  const r = N.useLastNotificationResponse(), d = r?.notification.request.content.data;
  return r && r.actionIdentifier === N.DEFAULT_ACTION_IDENTIFIER && typeof d?.path === "string" ? { id: r.notification.request.identifier, path: d.path, notice: typeof d.notice === "string" ? d.notice : null } : null;
}
export const tapDone = () => { void N.clearLastNotificationResponseAsync(); };
export const setUnread = (n: number) => { void N.setBadgeCountAsync(n).catch(() => {}); };
/** For signing out: takes our notifications off the screen and stops new ones, also without a connection. */
export async function forget() { await Promise.allSettled([N.dismissAllNotificationsAsync(), N.setBadgeCountAsync(0), ...(demo ? [] : [N.unregisterForNotificationsAsync()])]); }
/** Only for the test version, which has no server. The notification itself is real. */
export async function sample(title: string, body: string, path: string) { await channels(); await N.scheduleNotificationAsync({ content: { title, body, data: { path } }, trigger: Platform.OS === "android" ? { channelId: "alerts" } : null }); return true; }
