"""Shared helpers between the synchronous POST /research endpoint
(research.py) and the streaming WebSocket endpoint (websocket.py) — both
create a ResearchQuery row, run the same agent, and serialize the same
AgentState, so that logic lives here once instead of twice."""

from typing import Any, Dict

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.state import AgentState
from app.models.database import Firm, QueryStatus, ResearchQuery
from app.models.response import CitationResponse, ResearchResponse
from app.observability.prometheus_metrics import (
    record_circuit_split_detected,
    record_query_failure,
    record_query_success,
)

# Blended $/1K-token estimate across the deepseek-v4-flash / deepseek-v4-pro mix
# a query ends up using. Placeholder pending Section 5's real per-call usage
# tracking (app/observability/metrics.py) — same approximation pattern used
# for Section 2's ingestion cost estimate.
BLENDED_COST_PER_1K_TOKENS = 0.0003


def sanitize_query(raw: str) -> str:
    """Defense in depth alongside SafetyMiddleware's pattern check: strip
    control characters and collapse whitespace before it reaches any prompt."""
    cleaned = "".join(ch for ch in raw if ch == "\n" or ch.isprintable())
    return " ".join(cleaned.split())


def serialize_agent_state(state: AgentState, session_id: str) -> Dict[str, Any]:
    return {
        "session_id": session_id,
        "final_answer": state.get("final_answer"),
        "query_type": state.get("query_type"),
        "sub_tasks": state.get("sub_tasks"),
        "reasoning_chain": state.get("reasoning_chain"),
        "citations": state.get("citations"),
        "confidence": state.get("confidence"),
        "circuit_split": state.get("circuit_split"),
        "freshness_warnings": state.get("freshness_warnings"),
    }


def estimate_cost_usd(state: AgentState) -> float:
    return (state.get("token_count", 0) / 1000) * BLENDED_COST_PER_1K_TOKENS


def to_research_response(query_row: ResearchQuery) -> ResearchResponse:
    data = query_row.result_json or {}
    return ResearchResponse(
        id=str(query_row.id),
        session_id=data.get("session_id"),
        query=query_row.query_text,
        status=query_row.status.value,
        answer=data.get("final_answer"),
        citations=[CitationResponse(**c) for c in data.get("citations") or []],
        confidence=data.get("confidence"),
        reasoning_chain=data.get("reasoning_chain") or [],
        circuit_split=data.get("circuit_split"),
        freshness_warnings=data.get("freshness_warnings") or [],
        visa_category=query_row.visa_category,
        created_at=query_row.created_at,
        latency_ms=query_row.latency_ms,
        cost_usd=query_row.cost_usd,
    )


async def mark_failed(db: AsyncSession, query_row: ResearchQuery, error: str) -> None:
    query_row.status = QueryStatus.FAILED
    query_row.result_json = {"error": error}
    await db.commit()
    record_query_failure()


async def mark_completed(
    db: AsyncSession,
    query_row: ResearchQuery,
    firm: Firm,
    final_state: AgentState,
    session_id: str,
    latency_ms: int,
) -> None:
    query_row.status = QueryStatus.COMPLETED
    query_row.latency_ms = latency_ms
    query_row.cost_usd = estimate_cost_usd(final_state)
    query_row.result_json = serialize_agent_state(final_state, session_id)
    firm.queries_this_month += 1
    await db.commit()
    await db.refresh(query_row)

    record_query_success(
        visa_category=query_row.visa_category,
        model_tier=final_state.get("model_tier", "unknown"),
        query_type=final_state.get("query_type", "general"),
        loop_count=final_state.get("loop_count", 0),
        latency_ms=latency_ms,
    )
    if final_state.get("circuit_split") is not None and final_state["circuit_split"].get("split_exists"):
        record_circuit_split_detected()
