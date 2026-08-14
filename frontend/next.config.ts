import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Produces a minimal, self-contained server bundle (.next/standalone) so the
  // Docker image doesn't need to ship node_modules or the full build cache.
  output: "standalone",
};

export default nextConfig;
