"""Shared state and supporting types for the Planner -> Retriever ->
Validator LangGraph state machine.

Runtime dependencies (the session's ContextGraphManager, the shared
knowledge-base ContextGraphManager, the built tool list, the Chroma
collection, the embeddings client, and the Langfuse client) are deliberately
NOT part of AgentState — state is plain, serializable data (LangGraph
checkpoints it), while those are live connections. They're threaded through
via LangGraph's `config={"configurable": {...}}` on `graph.ainvoke(...)`
instead — see orchestrator.py's module docstring for the exact contract.
"""

import time
from typing import Dict, List, Optional, TypedDict


class RetrievedChunk(TypedDict):
    text: str
    source: str
    relevance: float
    doc_type: str


class RetrievedEntity(TypedDict):
    name: str
    subtype: str
    citation: Optional[str]
    relevance: float


class CircuitSplit(TypedDict):
    split_exists: bool
    circuits: Dict[str, str]  # e.g. {"broad": "9th Circuit", "narrow": "5th Circuit"}
    key_cases: List[str]
    detail: Optional[str]


class Citation(TypedDict):
    case_name: str
    citation_string: str
    court: Optional[str]
    url: Optional[str]


class ReasoningStep(TypedDict):
    step: int
    action: str
    finding: str
    confidence: float


class ToolCallRecord(TypedDict):
    tool: str
    args: Dict[str, str]


class AgentState(TypedDict):
    # Input
    query: str
    firm_id: str
    user_id: str
    session_id: str
    visa_category: Optional[str]

    # Planning
    query_type: str  # "h1b" | "asylum" | "family" | "removal" | "perm" | "general"
    sub_tasks: List[str]
    model_tier: str  # "deepseek-v4-flash" | "deepseek-v4-pro"

    # Retrieval
    retrieved_chunks: List[RetrievedChunk]
    retrieved_entities: List[RetrievedEntity]
    circuit_split: Optional[CircuitSplit]
    freshness_warnings: List[str]
    tool_calls: List[ToolCallRecord]  # every tool invocation made during retrieval, for WS streaming

    # Context Graph
    context_graph_summary: str  # serialized subgraph for prompt injection

    # Counters (guardrails)
    loop_count: int
    tool_call_count: int
    token_count: int
    start_time: float
    # How many net-new chunks the retriever added in the most recent pass.
    # The orchestrator uses this to short-circuit the retry loop when zero
    # new chunks are found — a second identical deterministic pass can only
    # ever return the same (already-deduplicated) results.
    new_chunks_count: int

    # Output
    draft_answer: Optional[str]
    final_answer: Optional[str]
    citations: List[Citation]
    confidence: float
    reasoning_chain: List[ReasoningStep]

    # Meta
    error: Optional[str]
    langfuse_trace_id: str


def new_agent_state(
    *,
    query: str,
    firm_id: str,
    user_id: str,
    session_id: str,
    langfuse_trace_id: str,
    visa_category: Optional[str] = None,
) -> AgentState:
    """Construct a fresh AgentState for a new research query, with every
    counter/collection field initialized so downstream nodes never have to
    guard against missing keys."""
    return AgentState(
        query=query,
        firm_id=firm_id,
        user_id=user_id,
        session_id=session_id,
        visa_category=visa_category,
        query_type="general",
        sub_tasks=[],
        model_tier="deepseek-v4-flash",
        retrieved_chunks=[],
        retrieved_entities=[],
        circuit_split=None,
        freshness_warnings=[],
        tool_calls=[],
        context_graph_summary="",
        loop_count=0,
        tool_call_count=0,
        token_count=0,
        start_time=time.time(),
        new_chunks_count=0,
        draft_answer=None,
        final_answer=None,
        citations=[],
        confidence=0.0,
        reasoning_chain=[],
        error=None,
        langfuse_trace_id=langfuse_trace_id,
    )
