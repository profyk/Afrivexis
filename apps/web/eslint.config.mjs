import next from "eslint-config-next/core-web-vitals";
import ts from "eslint-config-next/typescript";
const config = [...next, ...ts, { rules: { "@next/next/no-img-element": "off" } }, { ignores: [".next/**", "next-env.d.ts", "public/**", "playwright-report/**", "test-results/**"] }];
export default config;
