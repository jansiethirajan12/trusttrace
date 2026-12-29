import next from "eslint-config-next/core-web-vitals";
import typescript from "eslint-config-next/typescript";

const config = [...next, ...typescript, {
  // Logging in and out reloads the page on purpose: nothing of the previous person may stay in memory
  rules: { "@next/next/no-location-assign-relative-destination": "off" },
}, { ignores: [".next/", "next-env.d.ts"] }];
export default config;
