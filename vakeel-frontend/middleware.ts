import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { getToken } from "next-auth/jwt";

const PROTECTED_PREFIXES = ["/research", "/history", "/citations", "/settings"];

function originOf(url: string) {
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
}

// The browser talks directly to the FastAPI backend (lib/api.ts's axios
// client) and its socket.io server (lib/api.ts's `stream`), both on a
// different origin/port than this app — connect-src has to name them
// explicitly or every research/citation/billing call gets CSP-blocked.
const apiOrigin = originOf(process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000");
const wsOrigin = originOf(process.env.NEXT_PUBLIC_WS_URL ?? "http://localhost:8000");
const wsConnectSrc = wsOrigin ? wsOrigin.replace(/^http/, "ws") : null;
const connectSrc = ["'self'", apiOrigin, wsOrigin, wsConnectSrc].filter(Boolean).join(" ");

function buildCsp(nonce: string) {
  // Next.js injects its own inline bootstrap/hydration <script> tags on
  // every request. Without a nonce (or 'unsafe-inline') in script-src, CSP
  // blocks those scripts outright and the page never hydrates — React
  // never attaches, so framer-motion (and every other client behavior)
  // stays dead no matter what the component code does.
  const scriptSrc =
    process.env.NODE_ENV === "production"
      ? `'self' 'nonce-${nonce}' 'strict-dynamic'`
      : `'self' 'nonce-${nonce}' 'strict-dynamic' 'unsafe-eval'`;

  return [
    "default-src 'self'",
    `script-src ${scriptSrc}`,
    // Tailwind/Radix inject inline style attributes at runtime — 'unsafe-inline'
    // for style-src (not script-src) is the standard pragmatic allowance.
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: https:",
    "font-src 'self' data:",
    `connect-src ${connectSrc}`,
    "frame-ancestors 'none'",
  ].join("; ");
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const isProtected = PROTECTED_PREFIXES.some((prefix) => pathname.startsWith(prefix));

  if (isProtected) {
    const token = await getToken({ req: request, secret: process.env.NEXTAUTH_SECRET });

    if (!token) {
      const loginUrl = new URL("/login", request.url);
      loginUrl.searchParams.set("callbackUrl", pathname);
      return NextResponse.redirect(loginUrl);
    }

    if (!token.subscription_tier) {
      return NextResponse.redirect(new URL("/#pricing", request.url));
    }
  }

  // Skip CSP in development — 'strict-dynamic' breaks Next.js HMR/chunk
  // loading and causes ChunkLoadError timeouts on layout.js.
  if (process.env.NODE_ENV !== "production") {
    return NextResponse.next();
  }

  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const csp = buildCsp(nonce);

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);

  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
