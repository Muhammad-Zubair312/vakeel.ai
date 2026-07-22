import type { JWT } from "next-auth/jwt";
import type { NextAuthOptions } from "next-auth";
import CredentialsProvider from "next-auth/providers/credentials";
import GoogleProvider from "next-auth/providers/google";
import { loginRequest, refreshTokenRequest } from "@/lib/api";

// Refresh a bit before actual expiry so a request that starts just before
// the deadline doesn't race the token expiring mid-flight.
const REFRESH_SKEW_MS = 60 * 1000;

async function refreshAccessToken(token: JWT): Promise<JWT> {
  try {
    const refreshed = await refreshTokenRequest(token.refresh_token);
    return {
      ...token,
      access_token: refreshed.access_token,
      // Backend refresh tokens are single-use/rotated on every call (see
      // vakeel-backend/app/api/auth.py) — the old one is already deleted
      // server-side by the time this response comes back.
      refresh_token: refreshed.refresh_token,
      access_token_expires: Date.now() + refreshed.expires_in * 1000,
      error: undefined,
    };
  } catch {
    // Refresh token itself is invalid/expired/revoked — nothing to do but
    // flag it; session callback below surfaces this so httpClient can force
    // a sign-out instead of continuing to send a token that'll just 401.
    return { ...token, error: "RefreshAccessTokenError" };
  }
}

export const authOptions: NextAuthOptions = {
  session: { strategy: "jwt" },
  pages: {
    signIn: "/login",
  },
  providers: [
    CredentialsProvider({
      name: "Credentials",
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" },
      },
      async authorize(credentials) {
        if (!credentials?.email || !credentials?.password) {
          return null;
        }

        const account = await loginRequest(credentials.email, credentials.password);

        return {
          id: account.id,
          email: account.email,
          name: account.name,
          firmId: account.firm_id,
          firmName: account.firm_name,
          role: account.role,
          subscriptionTier: account.subscription_tier,
          accessToken: account.access_token,
          refreshToken: account.refresh_token,
          accessTokenExpires: Date.now() + account.expires_in * 1000,
        };
      },
    }),
    GoogleProvider({
      clientId: process.env.GOOGLE_CLIENT_ID ?? "",
      clientSecret: process.env.GOOGLE_CLIENT_SECRET ?? "",
    }),
  ],
  callbacks: {
    async jwt({ token, user }) {
      if (user) {
        token.user_id = user.id;
        token.firm_id = user.firmId;
        token.firm_name = user.firmName;
        token.role = user.role;
        token.subscription_tier = user.subscriptionTier;
        token.access_token = user.accessToken;
        token.refresh_token = user.refreshToken;
        token.access_token_expires = user.accessTokenExpires;
        return token;
      }

      if (Date.now() < token.access_token_expires - REFRESH_SKEW_MS) {
        return token;
      }

      return refreshAccessToken(token);
    },
    async session({ session, token }) {
      session.user.id = token.user_id;
      session.firm_id = token.firm_id;
      session.firm_name = token.firm_name;
      session.role = token.role;
      session.subscription_tier = token.subscription_tier;
      session.access_token = token.access_token;
      session.error = token.error;
      return session;
    },
  },
};
