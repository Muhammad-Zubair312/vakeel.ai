import axios, { type AxiosError } from "axios";
import { getSession, signOut } from "next-auth/react";
import { toast } from "sonner";
import type {
  BillingHistoryItem,
  Citation,
  QueryType,
  ResearchQuery,
  ResearchResult,
  SavedCitation,
  SubscriptionTier,
  TeamMember,
  UserRole,
} from "@/lib/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

// ---------------------------------------------------------------------------
// Plain fetch client — used only for unauthenticated flows (login/signup),
// which are not routed through `httpClient` below: those endpoints have their
// own error semantics (bad credentials is not a session expiry) that must not
// be intercepted by the 401 → sign-out handler meant for already-logged-in
// requests.
// ---------------------------------------------------------------------------

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(
      (body as { message?: string } | null)?.message ?? "Request failed",
      res.status
    );
  }

  return res.json() as Promise<T>;
}

export interface LoginResponse {
  id: string;
  email: string;
  name: string;
  firm_id: string;
  firm_name: string;
  role: UserRole;
  subscription_tier: SubscriptionTier;
  access_token: string;
  refresh_token: string;
  expires_in: number;
}

export function loginRequest(email: string, password: string): Promise<LoginResponse> {
  return apiFetch<LoginResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export interface RefreshResponse {
  access_token: string;
  refresh_token: string;
  expires_in: number;
}

// Called server-side from lib/auth.ts's jwt callback, not by browser code
// directly — same unauthenticated-apiFetch rationale as loginRequest above
// (a stale/revoked refresh token is an expected outcome, not a session
// expiry to intercept).
export function refreshTokenRequest(refreshToken: string): Promise<RefreshResponse> {
  return apiFetch<RefreshResponse>("/auth/refresh", {
    method: "POST",
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
}

export interface SignupPayload {
  email: string;
  password: string;
  full_name: string;
  firm_name: string;
  role: UserRole;
  subscription_tier: SubscriptionTier;
}

// Same shape as LoginResponse — signup logs the new account straight in, so
// the backend returns the same tokens + user/firm fields (see
// vakeel-backend/app/models/response.py's AuthResponse).
export type SignupResponse = LoginResponse;

export function signupRequest(payload: SignupPayload): Promise<SignupResponse> {
  return apiFetch<SignupResponse>("/auth/signup", {
    method: "POST",
    body: JSON.stringify({
      email: payload.email,
      password: payload.password,
      name: payload.full_name,
      firm_name: payload.firm_name,
      subscription_tier: payload.subscription_tier,
    }),
  });
}

export interface CheckoutSessionResponse {
  checkout_url: string;
}

// Unauthenticated variant used mid-signup, before a session exists — the firm
// id has to be passed explicitly since there's no bearer token yet.
export function createCheckoutSession(
  firmId: string,
  tier: SubscriptionTier
): Promise<CheckoutSessionResponse> {
  return apiFetch<CheckoutSessionResponse>("/billing/checkout", {
    method: "POST",
    body: JSON.stringify({ firm_id: firmId, tier }),
  });
}

// ---------------------------------------------------------------------------
// Authenticated axios client — attaches the session's bearer token to every
// request and centralizes 401/429/5xx handling for the rest of the app.
// ---------------------------------------------------------------------------

export const httpClient = axios.create({ baseURL: API_BASE_URL });

httpClient.interceptors.request.use(async (config) => {
  if (typeof window !== "undefined") {
    const session = await getSession();
    if (session?.error === "RefreshAccessTokenError") {
      // The jwt callback already tried and failed to refresh (refresh token
      // invalid/expired/revoked) — the access_token we'd attach is stale,
      // so don't bother sending a request that can only 401.
      await signOut({ callbackUrl: "/login" });
      throw new ApiError("Session expired", 401);
    }
    if (session?.access_token) {
      config.headers.Authorization = `Bearer ${session.access_token}`;
    }
  }
  return config;
});

httpClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ message?: string }>) => {
    const status = error.response?.status;

    if (status === 401 && typeof window !== "undefined") {
      signOut({ callbackUrl: "/login" });
    } else if (status === 429) {
      toast.warning("You're sending requests too quickly", {
        description: "Please wait a moment and try again.",
      });
    } else if (status && status >= 500) {
      toast.error("Something went wrong", {
        description: "Our servers had trouble with that request. Please try again.",
      });
    }

    return Promise.reject(new ApiError(error.response?.data?.message ?? error.message, status ?? 0));
  }
);

export function changePasswordRequest(currentPassword: string, newPassword: string): Promise<void> {
  return httpClient
    .post<void>("/account/password", {
      current_password: currentPassword,
      new_password: newPassword,
    })
    .then(() => undefined);
}

// ---------------------------------------------------------------------------
// Typed API surface
// ---------------------------------------------------------------------------

export interface PaginatedHistory {
  items: ResearchQuery[];
  total: number;
  page: number;
  page_size: number;
}

export interface HistoryFilters {
  search?: string;
  date_from?: string;
  date_to?: string;
  visa_category?: QueryType;
  confidence?: "high" | "medium" | "low";
}

export interface CitationFilters {
  court?: string;
  visa_category?: QueryType;
}

export interface Subscription {
  tier: SubscriptionTier;
  status: "active" | "cancelled" | "past_due";
  query_limit: number | null;
  queries_used: number;
  renews_at: string;
}

export type Invoice = BillingHistoryItem;

export const api = {
  research: {
    create: (query: string, filter?: QueryType) =>
      httpClient
        .post<ResearchResult>("/research", { query, query_type: filter })
        .then((res) => res.data),

    getHistory: (page: number, filters: HistoryFilters) =>
      httpClient
        .get<PaginatedHistory>("/research/history", { params: { page, ...filters } })
        .then((res) => res.data),

    getById: (id: string) => httpClient.get<ResearchResult>(`/research/${id}`).then((res) => res.data),

    // Context graph for a completed query — not included in the WebSocket
    // "complete" event (see vakeel-backend/app/api/websocket.py), so
    // hooks/useStream.ts fetches it separately once the answer lands.
    getGraph: (id: string) =>
      httpClient
        .get<{ nodes: unknown[]; edges: unknown[] }>(`/research/${id}/graph`)
        .then((res) => res.data),
  },

  citations: {
    save: (citation: Citation, notes?: string) =>
      httpClient.post<SavedCitation>("/citations", { ...citation, notes }).then((res) => res.data),

    list: (filters: CitationFilters) =>
      httpClient.get<SavedCitation[]>("/citations", { params: filters }).then((res) => res.data),

    delete: (id: string) => httpClient.delete<void>(`/citations/${id}`).then(() => undefined),

    export: (ids: string[]) =>
      httpClient
        .post<Blob>("/citations/export", { ids }, { responseType: "blob" })
        .then((res) => res.data),
  },

  firm: {
    getMembers: () => httpClient.get<TeamMember[]>("/firm/members").then((res) => res.data),

    invite: (email: string, role: UserRole) =>
      httpClient.post<void>("/firm/invite", { email, role }).then(() => undefined),

    removeMember: (userId: string) =>
      httpClient.delete<void>(`/firm/members/${userId}`).then(() => undefined),
  },

  billing: {
    getSubscription: () =>
      httpClient.get<Subscription>("/billing/subscription").then((res) => res.data),

    getHistory: () => httpClient.get<Invoice[]>("/billing/history").then((res) => res.data),

    // Authenticated variant — the firm id is resolved server-side from the
    // bearer token, unlike the standalone `createCheckoutSession` above used
    // during signup before a session exists.
    createCheckoutSession: (tier: SubscriptionTier) =>
      httpClient.post<{ url: string }>("/billing/checkout", { tier }).then((res) => res.data),

    cancelSubscription: () =>
      httpClient.post<void>("/billing/cancel", {}).then(() => undefined),
  },
};