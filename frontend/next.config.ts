import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The first textbook request loads the cached multilingual embedding model.
  experimental: { proxyTimeout: 120_000 },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    const internalBackend = process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000";
    return [
      {
        source: "/api/:path*",
        destination: `${internalBackend}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
