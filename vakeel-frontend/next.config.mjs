/** @type {import('next').NextConfig} */
const nextConfig = {
  // Required for the Docker runner stage, which copies only
  // .next/standalone instead of shipping full node_modules.
  output: "standalone",
};

export default nextConfig;
