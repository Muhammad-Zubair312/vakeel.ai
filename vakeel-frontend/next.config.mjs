import bundleAnalyzer from "@next/bundle-analyzer";

const withBundleAnalyzer = bundleAnalyzer({ enabled: process.env.ANALYZE === "true" });

function originOf(url) {
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
}

// The browser talks directly to the FastAPI backend (lib/api.ts's axios
// client) and its socket.io server (lib/api.ts's `stream`), both on a
// different origin/port than this app — connect-src has to name them
// explicitly or every research/citation/billing call gets CSP-blocked.
const apiOrigin = originOf(process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000");
const wsOrigin = originOf(process.env.NEXT_PUBLIC_WS_URL ?? "http://localhost:8000");
const connectSrc = ["'self'", apiOrigin, wsOrigin].filter(Boolean).join(" ");

// Next.js's dev server (fast refresh/HMR) needs 'unsafe-eval'; the
// production build doesn't — scope it to dev only rather than weakening
// the real CSP.
const scriptSrc = process.env.NODE_ENV === "production" ? "'self'" : "'self' 'unsafe-eval'";

const CSP = [
  "default-src 'self'",
  `script-src ${scriptSrc}`,
  // Tailwind/Radix inject inline style attributes at runtime — 'unsafe-inline'
  // for style-src (not script-src) is the standard pragmatic allowance.
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: https:",
  "font-src 'self' data:",
  `connect-src ${connectSrc}`,
  "frame-ancestors 'none'",
].join("; ");

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Required for the Docker runner stage, which copies only
  // .next/standalone instead of shipping full node_modules.
  output: "standalone",

  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-XSS-Protection", value: "1; mode=block" },
          { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
          { key: "Content-Security-Policy", value: CSP },
        ],
      },
    ];
  },
};

export default withBundleAnalyzer(nextConfig);
