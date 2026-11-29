import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "SunKe",
    short_name: "SunKe",
    description: "Fill any government form by talking, in your own language.",
    start_url: "/",
    display: "standalone",
    background_color: "#f5f5f4",
    theme_color: "#0f766e",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
  };
}
