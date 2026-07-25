import type { NextConfig } from "next";

const configuredBackendUrl =
  process.env.AGRISENSE_BACKEND_URL?.trim() ||
  (process.env.NODE_ENV === "development"
    ? process.env.NEXT_PUBLIC_API_URL?.trim()
    : "") ||
  "";
const backendUrl = configuredBackendUrl.replace(/\/$/, "");

const nextConfig: NextConfig = {
  reactStrictMode: true,
  transpilePackages: ["@agrisense/shared"],
  async rewrites() {
    if (!backendUrl) {
      return [];
    }
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backendUrl}/api/v1/:path*`,
      },
      {
        source: "/health",
        destination: `${backendUrl}/health`,
      },
      {
        source: "/ready",
        destination: `${backendUrl}/ready`,
      },
    ];
  },
};

export default nextConfig;
