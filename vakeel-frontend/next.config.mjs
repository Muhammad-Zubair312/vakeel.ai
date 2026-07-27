import bundleAnalyzer from "@next/bundle-analyzer";

const withBundleAnalyzer = bundleAnalyzer({ enabled: process.env.ANALYZE === "true" });

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Required for the Docker runner stage, which copies only
  // .next/standalone instead of shipping full node_modules.
  ...(process.env.STANDALONE_BUILD === "true" && { output: "standalone" }),

  // Fix ChunkLoadError timeout on Windows dev mode — webpack's default
  // filesystem watcher loses track of files, causing HMR chunk reloads
  // to time out after a few minutes.
  webpack: (config, { dev }) => {
    if (dev) {
      config.watchOptions = {
        poll: 1000,
        aggregateTimeout: 300,
      };
    }
    return config;
  },

  // Content-Security-Policy is set per-request in middleware.ts instead of
  // here — it needs a fresh nonce per request so Next.js's own inline
  // hydration bootstrap scripts are allowed to run. A static CSP header
  // here would combine with (not replace) the middleware one and block
  // those scripts again, since browsers enforce the intersection of
  // multiple CSP headers.
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-XSS-Protection", value: "1; mode=block" },
          { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
        ],
      },
    ];
  },
};

export default withBundleAnalyzer(nextConfig);
