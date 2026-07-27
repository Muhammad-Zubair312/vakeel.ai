import type { Metadata } from "next";
import { headers } from "next/headers";
import { Inter, JetBrains_Mono } from "next/font/google";
import { ThemeProvider } from "@/components/providers/theme-provider";
import { QueryProvider } from "@/components/providers/query-provider";
import { SessionProvider } from "@/components/providers/session-provider";
import { Toaster } from "@/components/ui/sonner";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
  preload: false,
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  display: "swap",
  preload: false,
});

export const metadata: Metadata = {
  title: {
    default: "Vakeel.ai — Legal Research for US Immigration Law",
    template: "%s · Vakeel.ai",
  },
  description:
    "AI-powered legal research agent specialized in US Immigration Law — citations, circuit splits, and reasoning chains you can trust.",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // next-themes injects its own inline anti-flash <script> tag, which the
  // CSP set in middleware.ts blocks unless it carries the same per-request
  // nonce middleware attached to the Content-Security-Policy header.
  const nonce = (await headers()).get("x-nonce") ?? undefined;

  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body
        className={`${inter.variable} ${jetbrainsMono.variable} font-sans antialiased`}
      >
        <noscript>
          <style>{`.scroll-reveal-fallback { opacity: 1 !important; transform: none !important; }`}</style>
        </noscript>
        <ThemeProvider
          attribute="class"
          defaultTheme="dark"
          forcedTheme="dark"
          disableTransitionOnChange
          nonce={nonce}
        >
          <SessionProvider>
            <QueryProvider>
              {children}
              <Toaster richColors position="bottom-right" theme="dark" />
            </QueryProvider>
          </SessionProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
