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
  }

  interface User {
    id: string;
    firmId: string;
    firmName: string;
    role: UserRole;
    subscriptionTier: SubscriptionTier;
    accessToken: string;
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
  }
}
