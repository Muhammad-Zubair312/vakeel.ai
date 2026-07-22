import type { DefaultSession } from "next-auth";
import type { UserRole, SubscriptionTier } from "@/lib/types";

declare module "next-auth" {
  interface Session {
    user: {
      id: string;
    } & DefaultSession["user"];
    firm_id: string;
    firm_name: string;
    role: UserRole;
    subscription_tier: SubscriptionTier;
    access_token: string;
    // Set when a background refresh (see lib/auth.ts's jwt callback) fails
    // — the refresh token was itself invalid/expired/revoked. httpClient's
    // session check signs the user out when this is present, since
    // continuing to use a stale access_token would just 401 anyway.
    error?: "RefreshAccessTokenError";
  }

  interface User {
    id: string;
    firmId: string;
    firmName: string;
    role: UserRole;
    subscriptionTier: SubscriptionTier;
    accessToken: string;
    refreshToken: string;
    // Epoch ms — when accessToken expires, from the login/refresh
    // response's expires_in (seconds).
    accessTokenExpires: number;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    user_id: string;
    firm_id: string;
    firm_name: string;
    role: UserRole;
    subscription_tier: SubscriptionTier;
    access_token: string;
    refresh_token: string;
    access_token_expires: number;
    error?: "RefreshAccessTokenError";
  }
}
