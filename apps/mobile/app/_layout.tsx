import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { AccountProvider } from "@/lib/account";
import { AppProvider } from "@/lib/app";
import { PushProvider } from "@/lib/push";
import { demo } from "@/lib/supabase";
import { ThemeProvider, useTheme } from "@/lib/theme";
import { DemoFrame, Overlay } from "@/lib/ui";
export { ErrorBoundary } from "expo-router";
export const unstable_settings = { initialRouteName: "(tabs)" };
function Screens() {
  const { C, dark } = useTheme();
  return <><StatusBar style={dark && !demo ? "light" : "dark"} /><DemoFrame><Stack screenOptions={{ headerTintColor: C.head, headerStyle: { backgroundColor: C.surface }, headerTitleStyle: { fontWeight: "600" }, headerBackTitle: "Back", contentStyle: { backgroundColor: C.page } }}><Stack.Screen name="(tabs)" options={{ headerShown: false, title: "Home" }} /></Stack></DemoFrame><Overlay /></>;
}
export default function Layout() { return <ThemeProvider><AppProvider><AccountProvider><PushProvider><Screens /></PushProvider></AccountProvider></AppProvider></ThemeProvider>; }
