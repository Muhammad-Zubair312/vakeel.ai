"""Retriever agent — runs hybrid search per sub-task, detects circuit
splits, flags USCIS policy freshness, and updates the live context graph.

Tool routing is a fixed query_type -> tool-name heuristic rather than
LLM-driven function calling. That keeps this deterministic and avoids a
throwaway "which tool should I call" round trip; it's a reasonable MVP
router, not a claim that it's the smartest possible one — a later revision
could hand the tool list to the model and let it choose.
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional

from langchain_core.runnables import RunnableConfig

from app.agents.guardrails import AgentGuardrails
from app.agents.state import AgentState, CircuitSplit, RetrievedChunk, RetrievedEntity
from app.agents.tracing import log_span
from app.graph.schema import EdgeType, GraphEdge
from app.graph.serializer import SubgraphSerializer

logger = logging.getLogger("vakeel.agents.retriever")

# Tools that take a free-text query/topic string, keyed by which kwarg they
# expect it under (their signatures differ — see app/agents/tools.py).
_TOOL_INVOKE_KEY = {
    "search_bia_decisions": "query",
    "search_circuit_opinions": "query",
    "get_uscis_policy": "topic",
}

_QUERY_TYPE_TOOLS: Dict[str, List[str]] = {
    "h1b": ["search_bia_decisions", "get_uscis_policy"],
    "asylum": ["search_bia_decisions", "search_circuit_opinions"],
    "family": ["get_uscis_policy"],
    "removal": ["search_bia_decisions", "search_circuit_opinions"],
    "perm": ["get_uscis_policy"],
    "general": ["search_bia_decisions", "get_uscis_policy"],
}

_serializer = SubgraphSerializer()


async def retriever_node(state: AgentState, config: RunnableConfig) -> AgentState:
    AgentGuardrails.check_tool_budget(state)
    AgentGuardrails.check_time_budget(state)

    configurable = (config or {}).get("configurable", {})
    tools_by_name = {t.name: t for t in configurable.get("tools", [])}
    context_graph = configurable["context_graph"]
    langfuse_client = configurable.get("langfuse_client")

    sub_tasks = state.get("sub_tasks") or [state["query"]]

    # A retrieve_more loop re-runs the same sub-tasks against the same tools,
    # so without dedup a second pass would re-add identical ChunkNodes to
    # Neo4j and duplicate entries in state on every loop iteration.
    seen_chunks = {(c["source"], c["text"]) for c in (state.get("retrieved_chunks") or [])}

    new_chunks: List[RetrievedChunk] = []
    freshness_warnings: List[str] = []
    new_tool_calls: List[Dict[str, Any]] = []
    tool_calls_made = 0

    for sub_task in sub_tasks:
        run = await _run_relevant_tools(sub_task, state.get("query_type", "general"), tools_by_name)
        tool_calls_made += len(run["tool_names"])
        new_tool_calls.extend(run["calls"])

        for hit in run["chunks"]:
            metadata = hit.get("metadata", {})
            title = metadata.get("title", sub_task)
            relevance = hit.get("relevance", 1.0)

            dedup_key = (title, hit["text"])
            if dedup_key in seen_chunks:
                continue
            seen_chunks.add(dedup_key)

            await context_graph.add_chunk(hit["text"], source=title, relevance=relevance)
            new_chunks.append(
                RetrievedChunk(
                    text=hit["text"],
                    source=title,
                    relevance=relevance,
                    doc_type=metadata.get("doc_type", "unknown"),
                )
            )
            _check_freshness(metadata, freshness_warnings)

    new_entities = _entities_from_chunks(new_chunks)

    circuit_split = await _detect_circuit_split(state["query"], tools_by_name)
    if circuit_split is not None:
        tool_calls_made += 1
        new_tool_calls.append({"tool": "detect_circuit_split", "args": {"legal_issue": state["query"]}})

    new_tool_call_count = state["tool_call_count"] + tool_calls_made
    AgentGuardrails.check_tool_budget({**state, "tool_call_count": new_tool_call_count})

    embeddings = configurable.get("embeddings")
    query_embedding = await embeddings.aembed_query(state["query"]) if embeddings else []
    context_graph_summary = await _serialize_session_subgraph(context_graph, query_embedding)

    reasoning_step = {
        "step": len(state.get("reasoning_chain") or []) + 1,
        "action": "retrieve_evidence",
        "finding": (
            f"Retrieved {len(new_chunks)} chunk(s) across {len(sub_tasks)} sub-task(s)"
            + ("; circuit split detected" if circuit_split and circuit_split.get("split_exists") else "")
        ),
        "confidence": 0.85 if new_chunks else 0.3,
    }

    new_state: AgentState = {
        **state,
        "retrieved_chunks": [*(state.get("retrieved_chunks") or []), *new_chunks],
        "retrieved_entities": [*(state.get("retrieved_entities") or []), *new_entities],
        "circuit_split": circuit_split,
        "freshness_warnings": [*(state.get("freshness_warnings") or []), *freshness_warnings],
        "tool_calls": [*(state.get("tool_calls") or []), *new_tool_calls],
        "context_graph_summary": context_graph_summary,
        "tool_call_count": new_tool_call_count,
        "loop_count": state["loop_count"] + 1,
        "reasoning_chain": [*(state.get("reasoning_chain") or []), reasoning_step],
        # Report how many *net-new* chunks this pass produced so the
        # orchestrator can short-circuit immediately when the value is 0 —
        # a repeated deterministic search against the same tools/query will
        # always return 0 here after the first pass, so there's no point
        # looping further.
        "new_chunks_count": len(new_chunks),
    }

    log_span(
        langfuse_client,
        state["langfuse_trace_id"],
        "retriever",
        input_data={"sub_tasks": sub_tasks},
        output_data={"chunks": len(new_chunks), "tool_calls": tool_calls_made},
        metadata={"circuit_split_detected": bool(circuit_split and circuit_split.get("split_exists"))},
    )

    return new_state


async def _invoke_one_tool(name: str, tool: Any, args: Dict[str, Any]) -> Optional[Any]:
    try:
        return await tool.ainvoke(args)
    except Exception as exc:  # noqa: BLE001 — one failing tool shouldn't sink the whole sub-task
        logger.warning("retriever.tool_call_failed", extra={"tool": name, "error": str(exc)})
        return None


async def _run_relevant_tools(
    sub_task: str, query_type: str, tools_by_name: Dict[str, Any]
) -> Dict[str, Any]:
    tool_names = _QUERY_TYPE_TOOLS.get(query_type, _QUERY_TYPE_TOOLS["general"])
    runnable = [(name, tools_by_name[name], {_TOOL_INVOKE_KEY[name]: sub_task}) for name in tool_names if name in tools_by_name]

    # Independent lookups (BIA/circuit-opinion search, USCIS policy) against
    # different backends (Chroma, Neo4j) — nothing here depends on another
    # tool's result, so running them concurrently instead of one-at-a-time
    # turns N sequential round trips into the slowest single one.
    results = await asyncio.gather(*(_invoke_one_tool(name, tool, args) for name, tool, args in runnable))

    hits: List[Dict[str, Any]] = []
    used: List[str] = []
    calls: List[Dict[str, Any]] = []

    for (name, _tool, args), result in zip(runnable, results):
        if result is None:
            continue
        used.append(name)
        calls.append({"tool": name, "args": args})
        if isinstance(result, list):
            hits.extend(h for h in result if isinstance(h, dict) and h.get("text"))
        elif isinstance(result, dict) and result.get("found"):
            hits.append(result)

    return {"chunks": hits, "tool_names": used, "calls": calls}


def _entities_from_chunks(chunks: List[RetrievedChunk]) -> List[RetrievedEntity]:
    """Derive a lightweight entity list from the documents the chunks came
    from, without a separate knowledge-base lookup — a full KB scan per
    retrieval call doesn't scale as the corpus grows, and everything needed
    (name, doc type, best relevance seen) is already in hand from the chunks."""
    by_title: Dict[str, RetrievedEntity] = {}
    for chunk in chunks:
        title = chunk["source"]
        entry = by_title.setdefault(
            title, RetrievedEntity(name=title, subtype=chunk["doc_type"], citation=None, relevance=0.0)
        )
        entry["relevance"] = max(entry["relevance"], chunk["relevance"])
    return list(by_title.values())


def _check_freshness(metadata: Dict[str, Any], freshness_warnings: List[str]) -> None:
    if metadata.get("doc_type") != "uscis_policy":
        return
    # Section 2's ingestion metadata doesn't carry a per-section "last
    # updated" date yet, so we can't compute real staleness — flag every
    # USCIS hit for a manual currency check rather than pretending to know.
    freshness_warnings.append(
        f"USCIS policy content from {metadata.get('title', 'unknown source')} — verify against the "
        "live Policy Manual for updates since ingestion; last-updated tracking isn't wired in yet."
    )


async def _detect_circuit_split(query: str, tools_by_name: Dict[str, Any]) -> Optional[CircuitSplit]:
    tool = tools_by_name.get("detect_circuit_split")
    if tool is None:
        return None
    try:
        return await tool.ainvoke({"legal_issue": query})
    except Exception as exc:  # noqa: BLE001
        logger.warning("retriever.circuit_split_check_failed", extra={"error": str(exc)})
        return None


async def _serialize_session_subgraph(context_graph, query_embedding: List[float]) -> str:
    subgraph_nodes = await context_graph.get_relevant_subgraph(query_embedding=query_embedding, max_nodes=200)
    if not subgraph_nodes:
        return _serializer.serialize([], [])

    node_ids = {n.id for n in subgraph_nodes}
    graph_export = await context_graph.export_graph_for_viz()
    subgraph_edges = [
        GraphEdge(
            source_id=e["source"],
            target_id=e["target"],
            type=EdgeType(e["type"]),
            weight=e.get("weight", 1.0),
            properties=e.get("properties", {}),
        )
        for e in graph_export["edges"]
        if e["source"] in node_ids and e["target"] in node_ids
    ]
    return _serializer.serialize(subgraph_nodes, subgraph_edges)
