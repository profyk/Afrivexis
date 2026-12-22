import type { ExpoConfig } from "expo/config";
/** Public settings only. Everything here ships inside the app. */
const site = process.env.EXPO_PUBLIC_SITE_URL ?? "http://localhost:3000";
const config: ExpoConfig = {
  name: "Afrivexis", slug: "afrivexis", version: "1.0.0", scheme: "afrivexis", orientation: "default", userInterfaceStyle: "light", icon: "./assets/icon.png",
  ios: { bundleIdentifier: "com.afrivexis.app", supportsTablet: true, associatedDomains: [`applinks:${new URL(site).hostname}`], infoPlist: { ITSAppUsesNonExemptEncryption: false } },
  android: { package: "com.afrivexis.app", allowBackup: false, adaptiveIcon: { foregroundImage: "./assets/adaptive.png", backgroundColor: "#ffffff" }, permissions: ["INTERNET"],
    intentFilters: [{ action: "VIEW", autoVerify: true, category: ["BROWSABLE", "DEFAULT"], data: ["/opportunities", "/companies", "/learn"].map((pathPrefix) => ({ scheme: "https", host: new URL(site).hostname, pathPrefix })) }] },
  web: { bundler: "metro", output: "single", favicon: "./assets/icon.png" },
  plugins: ["expo-router", "expo-secure-store", "expo-localization", "expo-web-browser", ["expo-splash-screen", { image: "./assets/splash.png", imageWidth: 180, backgroundColor: "#ffffff" }]],
  experiments: { typedRoutes: false },
};
export default config;
