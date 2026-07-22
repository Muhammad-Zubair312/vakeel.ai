import type { NextAuthOptions } from "next-auth";
import CredentialsProvider from "next-auth/providers/credentials";
import GoogleProvider from "next-auth/providers/google";
import { loginRequest } from "@/lib/api";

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
      }
      return token;
    },
    async session({ session, token }) {
      session.user.id = token.user_id;
      session.firm_id = token.firm_id;
      session.firm_name = token.firm_name;
      session.role = token.role;
      session.subscription_tier = token.subscription_tier;
      session.access_token = token.access_token;
      return session;
    },
  },
};
