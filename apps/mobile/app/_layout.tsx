import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { AppProvider } from "@/lib/app";
import { C, Overlay } from "@/lib/ui";
export { ErrorBoundary } from "expo-router";
export const unstable_settings = { initialRouteName: "(tabs)" };
export default function Layout() {
  return <AppProvider><StatusBar style="dark" /><Stack screenOptions={{ headerTintColor: C.navy, headerTitleStyle: { fontWeight: "600" }, headerBackTitle: "Back", contentStyle: { backgroundColor: C.white } }}><Stack.Screen name="(tabs)" options={{ headerShown: false, title: "Home" }} /></Stack><Overlay /></AppProvider>;
}
