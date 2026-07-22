"""Pydantic response models for the API layer."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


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
