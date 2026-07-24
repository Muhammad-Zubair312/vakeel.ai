"""Pydantic response models for the API layer."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

# Every ResearchResponse carries this by default (see the field below) — the
# frontend already renders it unconditionally (see
# vakeel-frontend/components/research/streaming-answer.tsx's Disclosure and
# lib/types.ts's `disclaimer: string`), but nothing on the backend was ever
# setting it, so real responses sent `undefined` for a required field. Found
# during Section 5's launch-checklist pass ("UPL disclaimer on every
# response") — fixed here rather than just flagged, since it's exactly the
# kind of gap that matters for a legal-adjacent product.
UPL_DISCLAIMER = (
    "This response is AI-generated legal research for informational purposes only. "
    "It does not constitute legal advice, does not create an attorney-client relationship, "
    "and should not be relied upon as a substitute for consultation with a licensed "
    "immigration attorney. Verify all citations independently before relying on them."
)


class CitationResponse(BaseModel):
    case_name: str
    citation_string: str
    court: Optional[str] = None
    url: Optional[str] = None


class ReasoningStepResponse(BaseModel):
    step: int
    action: str
    finding: str
    confidence: float


class ResearchResponse(BaseModel):
    id: str
    session_id: Optional[str] = None
    query: str
    status: str
    answer: Optional[str] = None
    citations: List[CitationResponse] = []
    confidence: Optional[float] = None
    reasoning_chain: List[ReasoningStepResponse] = []
    circuit_split: Optional[Dict[str, Any]] = None
    freshness_warnings: List[str] = []
    visa_category: Optional[str] = None
    created_at: datetime
    latency_ms: Optional[int] = None
    cost_usd: Optional[float] = None
    disclaimer: str = Field(default=UPL_DISCLAIMER)


class GraphNodeResponse(BaseModel):
    id: str
    type: str
    label: str
    properties: Dict[str, Any]
    relevance_score: float
    timestamp: float


class GraphEdgeResponse(BaseModel):
    source: str
    target: str
    type: str
    weight: float
    properties: Dict[str, Any]


class ContextGraphResponse(BaseModel):
    nodes: List[GraphNodeResponse]
    edges: List[GraphEdgeResponse]


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class AuthResponse(TokenResponse):
    """Tokens plus the user/firm fields the frontend's NextAuth
    CredentialsProvider needs to populate the session (see
    vakeel-frontend/lib/auth.ts's authorize callback) — without these,
    the session JWT never gets a subscription_tier and middleware.ts
    bounces every authenticated route back to pricing."""

    id: str
    email: str
    name: str
    firm_id: str
    firm_name: str
    role: str
    subscription_tier: str


class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    role: str
    firm_id: str
    is_active: bool


class FirmResponse(BaseModel):
    id: str
    name: str
    subscription_tier: str
    queries_this_month: int


class MeResponse(BaseModel):
    user: UserResponse
    firm: FirmResponse


class MessageResponse(BaseModel):
    message: str
