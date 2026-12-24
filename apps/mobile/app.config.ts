import type { ExpoConfig } from "expo/config";
/** Public settings only. Everything here ships inside the app. */
const site = process.env.EXPO_PUBLIC_SITE_URL ?? "http://localhost:3000";
/** The test version with made-up records installs beside the real app, under its own name. See docs/TESTING.md. */
const demo = process.env.EXPO_PUBLIC_DEMO === "1", id = demo ? "com.afrivexis.test" : "com.afrivexis.app";
const config: ExpoConfig = {
  name: demo ? "Afrivexis Test" : "Afrivexis", slug: "afrivexis", version: "1.0.0", scheme: demo ? "afrivexis-test" : "afrivexis", orientation: "default", userInterfaceStyle: "automatic", icon: "./assets/icon.png",
  ios: { bundleIdentifier: id, supportsTablet: true, associatedDomains: [`applinks:${new URL(site).hostname}`], infoPlist: { ITSAppUsesNonExemptEncryption: false } },
  android: { package: id, allowBackup: false, adaptiveIcon: { foregroundImage: "./assets/adaptive.png", backgroundColor: "#06225a" }, permissions: ["INTERNET"], ...(!demo && process.env.GOOGLE_SERVICES_JSON ? { googleServicesFile: process.env.GOOGLE_SERVICES_JSON } : {}),
    intentFilters: demo ? [] : [{ action: "VIEW", autoVerify: true, category: ["BROWSABLE", "DEFAULT"], data: ["/opportunities", "/companies", "/learn"].map((pathPrefix) => ({ scheme: "https", host: new URL(site).hostname, pathPrefix })) }] },
  // Made in Expo, see docs/INTEGRATIONS.md. Without them the app works, and notifications say that they could not be switched on.
  extra: { eas: { projectId: process.env.EXPO_PUBLIC_EAS_PROJECT_ID } },
  web: { bundler: "metro", output: "single", favicon: "./assets/icon.png" },
  plugins: ["expo-router", "expo-secure-store", "expo-system-ui", "expo-localization", "expo-web-browser", ["expo-notifications", { icon: "./assets/notification.png", color: "#06225a", defaultChannel: "alerts" }], ["expo-splash-screen", { image: "./assets/splash.png", imageWidth: 180, backgroundColor: "#ffffff", dark: { image: "./assets/adaptive.png", backgroundColor: "#0a1428" } }]],
  experiments: { typedRoutes: false },
};
export default config;
