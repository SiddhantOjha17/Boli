import type { NextConfig } from "next";

const backend = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // Finding a form online and reading it takes a minute or two; the default proxy limit is 30 s.
  experimental: { proxyTimeout: 240_000 },
  // The browser talks to /api on this origin; Next forwards it to FastAPI. One public URL (the
  // tunnel) is enough, and there is no CORS to configure.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/:path*` }];
  },
  // Let a phone reach the dev server through an HTTPS tunnel (needed for microphone access).
  allowedDevOrigins: ["*.ngrok-free.app", "*.ngrok-free.dev", "*.ngrok.app", "*.ngrok.dev"],
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
