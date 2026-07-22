// ---------------------------------------------------------------------------
// Research types
// ---------------------------------------------------------------------------

export type ResearchQueryStatus =
  | "pending"
  | "streaming"
  | "completed"
  | "failed";

export const QUERY_TYPES = ["All", "H-1B", "Asylum", "Family-Based", "Removal", "PERM"] as const;
export type QueryType = (typeof QUERY_TYPES)[number];

export interface ResearchQuery {
  id: string;
  query: string;
  status: ResearchQueryStatus;
  created_at: string;
  firm_id: string;
  query_type: QueryType;
}

export interface ResearchResult {
  answer: string;
  citations: Citation[];
  confidence: number;
  circuit_split: CircuitSplit | null;
  reasoning_chain: ReasoningStep[];
  disclaimer: string;
  freshness_warning: string | null;
}

export interface Citation {
  case_name: string;
  citation_string: string;
  court: string;
  date: string;
  url: string;
  is_valid: boolean;
  superseded_by: string | null;
}

export interface SavedCitation extends Citation {
  id: string;
  saved_at: string;
  notes: string;
  tags: string[];
  visa_category: QueryType | null;
}

export interface CircuitSplit {
  exists: boolean;
  issue: string;
  circuits: {
    broad: string[];
    narrow: string[];
  };
  client_jurisdiction_note: string | null;
}

export type ReasoningAction =
  | "search"
  | "retrieve"
  | "analyze"
  | "cross_reference"
  | "synthesize";

export interface ReasoningStep {
  step_number: number;
  action: ReasoningAction;
  finding: string;
  confidence: number;
}

// ---------------------------------------------------------------------------
// Context Graph types
// ---------------------------------------------------------------------------

export type GraphNodeType = "entity" | "chunk" | "reasoning" | "tool_call";

export interface GraphNodeMetadata {
  description?: string;
  source?: string;
  timestamp?: string;
  [key: string]: string | number | boolean | undefined;
}

export interface GraphNode {
  id: string;
  type: GraphNodeType;
  label: string;
  metadata: GraphNodeMetadata;
}

export type GraphEdgeType =
  | "cites"
  | "overturns"
  | "circuit_split_with"
  | "superseded_by"
  | "establishes_standard";

export interface GraphEdge {
  source: string;
  target: string;
  type: GraphEdgeType;
  weight: number;
}

export interface ContextGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
  query_id: string;
}

// ---------------------------------------------------------------------------
// Auth types
// ---------------------------------------------------------------------------

export type UserRole = "admin" | "attorney" | "paralegal";
export type SubscriptionTier = "solo" | "firm" | "enterprise";

export interface User {
  id: string;
  email: string;
  name: string;
  firm_id: string;
  role: UserRole;
  subscription_tier: SubscriptionTier;
}

export interface Firm {
  id: string;
  name: string;
  subscription_tier: SubscriptionTier;
  query_count_this_month: number;
}

// ---------------------------------------------------------------------------
// Firm & team types
// ---------------------------------------------------------------------------

export type TeamMemberStatus = "active" | "pending";

export interface TeamMember {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  status: TeamMemberStatus;
}

export interface PendingInvite {
  email: string;
  role: UserRole;
  sent_at: string;
}

export interface BillingHistoryItem {
  id: string;
  date: string;
  amount: number;
  invoice_url: string;
}
