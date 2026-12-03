import type { Metadata, Viewport } from "next";
import "./globals.css";

// System fonts only. So the build and the browser make no request to a font service.
export const metadata: Metadata = {
  title: "SLT Sales Chat",
  description: "Product assistant for the SLT business sales team",
  robots: { index: false, follow: false },
  icons: { icon: "/favicon.svg" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0b3a82",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full">
      <body className="h-full">{children}</body>
    </html>
  );
}
