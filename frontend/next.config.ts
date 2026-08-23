import type { NextConfig } from "next";

// Backend URL used server-side only, to proxy /api/* — not baked into the client
// bundle (that's what NEXT_PUBLIC_ vars are for). Reusing NEXT_PUBLIC_API_URL here
// is fine: this runs in the Next.js server process, which can read any env var
// regardless of the NEXT_PUBLIC_ prefix; the prefix only controls client bundling.
const BACKEND_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const nextConfig: NextConfig = {
  // Produces a minimal, self-contained server bundle (.next/standalone) so the
  // Docker image doesn't need to ship node_modules or the full build cache.
  output: "standalone",
  async rewrites() {
    // Proxy /api/* through this Next.js server instead of the browser calling the
    // backend's own origin directly. Frontend and backend are separate Railway
    // services on different domains, which made the auth cookie a third-party
    // cookie (SameSite=None) — silently blocked by some mobile browsers, breaking
    // login with no visible error. Routing through the frontend's own origin makes
    // the cookie first-party, unaffected by third-party cookie blocking.
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` }];
  },
};

export default nextConfig;
