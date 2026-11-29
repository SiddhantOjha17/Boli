import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SunKe",
  description: "Fill any government form by talking, in your own language.",
  applicationName: "SunKe",
  appleWebApp: { capable: true, title: "SunKe", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0f766e",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full">
      <body className="min-h-full bg-stone-100 text-stone-900 antialiased">{children}</body>
    </html>
  );
}
