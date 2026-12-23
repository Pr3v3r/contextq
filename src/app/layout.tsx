import type { Metadata, Viewport } from "next";

import "./globals.css";
import { SessionProvider } from "next-auth/react";
import ToastContainer from "@/components/ToastContainer";

export const metadata: Metadata = {
  title: "ContextQ",
  description: "AI-powered document intelligence platform",
  manifest: "/manifest.json",
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "ContextQ",
  },
};

export const viewport: Viewport = {
  themeColor: "#F2C2D6",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
<html lang="en" suppressHydrationWarning className="h-full antialiased">
  <body className="min-h-full flex flex-col">
    <script dangerouslySetInnerHTML={{
      __html: `
        const theme = localStorage.getItem('theme');
        if (theme === 'dark' || (!theme && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
          document.documentElement.classList.add('dark');
        }
      `
    }} />
    <SessionProvider>
      {children}
      <ToastContainer />
    </SessionProvider>
  </body>
</html>
  );
}