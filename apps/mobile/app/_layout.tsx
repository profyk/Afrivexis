import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { AppProvider } from "@/lib/app";
import { C, DemoFrame, Overlay } from "@/lib/ui";
export { ErrorBoundary } from "expo-router";
export const unstable_settings = { initialRouteName: "(tabs)" };
export default function Layout() {
  return <AppProvider><StatusBar style="dark" /><DemoFrame><Stack screenOptions={{ headerTintColor: C.navy, headerTitleStyle: { fontWeight: "600" }, headerBackTitle: "Back", contentStyle: { backgroundColor: C.white } }}><Stack.Screen name="(tabs)" options={{ headerShown: false, title: "Home" }} /></Stack></DemoFrame><Overlay /></AppProvider>;
}
