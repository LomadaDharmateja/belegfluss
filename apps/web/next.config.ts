import path from "node:path";
import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

// Messages and locale come from src/i18n/request.ts (no locale in the URL, see ADR-0010).
const withNextIntl = createNextIntlPlugin();

const securityHeaders = [
  // ASVS 5.0 V3.4.1 (M9a): browsers keep to HTTPS for a year.
  { key: "Strict-Transport-Security", value: "max-age=31536000" },
  // A first content policy (M9a, ZAP): no framing, no <base> injection, no plugins, forms only to
  // this site (they're handled in JavaScript). Restricting scripts and connections needs nonces and a
  // browser check of the sign-in flow: an accepted gap for now (docs/security/asvs-l1.md).
  {
    key: "Content-Security-Policy",
    value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'",
  },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

const nextConfig: NextConfig = {
  // Small self-contained server for the Docker image.
  output: "standalone",
  // Monorepo: trace files from the repository root (Next.js "output" docs, caveats).
  outputFileTracingRoot: path.join(__dirname, "../../"),
  poweredByHeader: false,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default withNextIntl(nextConfig);
