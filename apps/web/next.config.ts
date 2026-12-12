import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Enable standalone output for Docker deployment
  output: process.env.NEXT_BUILD_STANDALONE === "true" ? "standalone" : undefined,
  experimental: {
    typedRoutes: false,
  },
};

export default nextConfig;
