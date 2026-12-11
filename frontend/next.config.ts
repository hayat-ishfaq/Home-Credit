import type { NextConfig } from "next";

const pages = process.env.PAGES_BUILD === "true";

const nextConfig: NextConfig = {
  output: pages ? "export" : "standalone",
  basePath: pages ? process.env.PAGES_BASE_PATH : "",
  trailingSlash: pages,
  env: { NEXT_PUBLIC_STATIC_DEMO: pages ? "true" : "false" },
  ...(!pages && {
    async rewrites() {
      return [
        { source: "/history/:predictionId", destination: "/history/detail?id=:predictionId" },
        { source: "/api/:path*", destination: (process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000") + "/:path*" },
      ];
    },
  }),
  cacheComponents: !pages,
  partialPrefetching: !pages,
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
