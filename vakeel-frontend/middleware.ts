import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { getToken } from "next-auth/jwt";

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  const token = await getToken({ req: request, secret: process.env.NEXTAUTH_SECRET });

  if (!token) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("callbackUrl", pathname);
    return NextResponse.redirect(loginUrl);
  }

  if (!token.subscription_tier) {
    return NextResponse.redirect(new URL("/#pricing", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/research/:path*",
    "/history/:path*",
    "/citations/:path*",
    "/settings/:path*",
  ],
};
