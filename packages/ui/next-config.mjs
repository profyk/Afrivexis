/** The settings of the website, the admin panel and the merchant portal.
 * @type {import("next").NextConfig} */
const config = {
  transpilePackages: ["@afrivexis/shared", "@afrivexis/ui"],
  poweredByHeader: false,
  agentRules: false,
  images: { unoptimized: true },
  async headers() {
    return [
      { source: "/(.*)", headers: [
        { key: "x-content-type-options", value: "nosniff" }, { key: "x-frame-options", value: "DENY" }, { key: "referrer-policy", value: "strict-origin-when-cross-origin" },
        { key: "permissions-policy", value: "camera=(), microphone=(), geolocation=(), payment=()" }, { key: "strict-transport-security", value: "max-age=63072000; includeSubDomains" }] },
      { source: "/sw.js", headers: [{ key: "cache-control", value: "no-cache" }] },
    ];
  },
};
export default config;
