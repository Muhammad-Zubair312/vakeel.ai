"""Validator agent — verifies citations against the knowledge graph, flags
vacated/superseded authority, drafts the final structured answer (using the
model tier the Planner selected), and appends the UPL disclaimer."""

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, Field, ValidationError

from app.agents.guardrails import AgentGuardrails
from app.agents.llm_client import call_llm
from app.agents.state import AgentState, Citation
from app.agents.tracing import log_span
from app.graph.schema import EdgeType, NodeType

logger = logging.getLogger("vakeel.agents.validator")

_MAX_REPAIR_ATTEMPTS = 2
_JSON_BLOCK_PATTERN = re.compile(r"\{.*\}", re.DOTALL)

_UPL_DISCLAIMER = (
    "\n\n---\n"
    "*This response is AI-generated legal research support, not legal advice, "
    "and does not create an attorney-client relationship. It must be reviewed "
    "by a licensed attorney before being relied upon or communicated to a client.*"
)

_SYSTEM_PROMPT = """You are a US immigration law research assistant drafting a \
final answer for a supervising attorney. Base your answer ONLY on the \
evidence in the "Current Knowledge Graph" context provided — do not invent \
citations or legal principles not present there.

Respond with ONLY a JSON object — no prose, no markdown fences:

{
  "answer": "string — the full researched answer, in clear prose with inline citations",
  "citations": [
    {"case_name": "string", "citation_string": "string", "court": "string or null", "url": "string or null"}
  ],
  "confidence": 0.0 to 1.0,
  "caveats": ["string", ...]
}

If the evidence is insufficient to answer confidently, say so in "answer" and \
set "confidence" below 0.5 rather than guessing."""


class _CitationSchema(BaseModel):
    case_name: str
    citation_string: str
    court: Optional[str] = None
    url: Optional[str] = None


class _FinalAnswerSchema(BaseModel):
    answer: str
    citations: List[_CitationSchema] = Field(default_factory=list)
    confidence: float = 0.5
    caveats: List[str] = Field(default_factory=list)


async def validator_node(state: AgentState, config: RunnableConfig) -> AgentState:
    AgentGuardrails.check_time_budget(state)

    configurable = (config or {}).get("configurable", {})
    kb_graph = configurable.get("kb_graph")
    langfuse_client = configurable.get("langfuse_client")

    verified, integrity_notes = await _verify_citations(state, kb_graph)
    parsed, tokens_used = await _draft_answer(state)

    new_token_count = state["token_count"] + tokens_used
    AgentGuardrails.check_token_budget(new_token_count, state)

    final_citations = _reconcile_citations(parsed.citations, verified)
    confidence = _final_confidence(parsed.confidence, integrity_notes, state)
    final_answer = parsed.answer + _UPL_DISCLAIMER

    reasoning_step = {
        "step": len(state.get("reasoning_chain") or []) + 1,
        "action": "validate_and_draft",
        "finding": (
            f"Drafted final answer with {len(final_citations)} citation(s); "
            f"{len(integrity_notes)} integrity note(s); confidence={confidence:.2f}"
        ),
        "confidence": confidence,
    }

    new_state: AgentState = {
        **state,
        "draft_answer": parsed.answer,
        "final_answer": final_answer,
        "citations": final_citations,
        "confidence": confidence,
        "token_count": new_token_count,
        "loop_count": state["loop_count"] + 1,
        "reasoning_chain": [*(state.get("reasoning_chain") or []), reasoning_step],
        "freshness_warnings": [*(state.get("freshness_warnings") or []), *integrity_notes],
    }

    log_span(
        langfuse_client,
        state["langfuse_trace_id"],
        "validator",
        input_data={"model_tier": state.get("model_tier"), "citations_proposed": len(parsed.citations)},
        output_data={"confidence": confidence, "citations": len(final_citations)},
        metadata={"integrity_notes": integrity_notes},
    )

    return new_state


async def _verify_citations(state: AgentState, kb_graph: Any) -> Tuple[Dict[str, bool], List[str]]:
    """Confirm every entity the retriever surfaced actually exists in the KB
    graph, and flag anything vacated/overturned/superseded."""
    verified: Dict[str, bool] = {}
    notes: List[str] = []

    if kb_graph is None:
        return verified, notes

    seen_names = {e["name"] for e in (state.get("retrieved_entities") or [])}
    for name in seen_names:
        entity_id = await kb_graph.find_node_by_property(NodeType.ENTITY, "name", name)
        verified[name] = entity_id is not None
        if entity_id is None:
            continue

        incoming = await kb_graph.get_edges_for_node(entity_id, direction="incoming")
        if any(e.type == EdgeType.OVERTURNS for e in incoming):
            notes.append(f"{name} has been overturned/vacated by a later decision — do not cite as controlling.")

        superseded = await kb_graph.get_edges_for_node(
            entity_id, direction="outgoing", edge_type=EdgeType.SUPERSEDED_BY
        )
        if superseded:
            target = await kb_graph.get_node(superseded[0].target_id)
            notes.append(f"{name} was superseded by {target.label if target else 'a later authority'}.")

    return verified, notes


async def _draft_answer(state: AgentState) -> Tuple[_FinalAnswerSchema, int]:
    prompt = (
        f"Query: {state['query']}\n\n"
        f"{state.get('context_graph_summary') or '(no context graph summary available)'}\n\n"
        f"Freshness/integrity notes: {state.get('freshness_warnings') or 'none'}\n\n"
        f"Circuit split info: {state.get('circuit_split') or 'none detected'}"
    )

    model_tier = state.get("model_tier") or "deepseek-chat"
    tokens_used = 0
    last_error: Optional[str] = None

    for attempt in range(_MAX_REPAIR_ATTEMPTS + 1):
        repair_note = (
            f"\n\nYour previous response was invalid: {last_error}. "
            "Return ONLY valid JSON matching the schema."
            if last_error
            else ""
        )
        # deepseek-reasoner doesn't support JSON mode — see llm_client.py.
        response_format = {"type": "json_object"} if model_tier == "deepseek-chat" else None

        result = await call_llm(
            prompt=prompt + repair_note,
            model_tier=model_tier,
            system_prompt=_SYSTEM_PROMPT,
            response_format=response_format,
            temperature=0.0,
        )
        tokens_used += result["input_tokens"] + result["output_tokens"]

        try:
            payload = _extract_json(result["content"])
            parsed = _FinalAnswerSchema.model_validate(payload)
            return parsed, tokens_used
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = str(exc)
            logger.warning("validator.schema_repair", extra={"attempt": attempt, "error": last_error})

    # All repair attempts exhausted — degrade gracefully rather than crash the request.
    return (
        _FinalAnswerSchema(
            answer=(
                "I was unable to produce a fully structured answer for this query. "
                "Please review the retrieved evidence directly."
            ),
            confidence=0.2,
        ),
        tokens_used,
    )


def _extract_json(content: str) -> Dict[str, Any]:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass

    match = _JSON_BLOCK_PATTERN.search(content)
    if not match:
        raise json.JSONDecodeError("No JSON object found in model output", content, 0)
    return json.loads(match.group(0))


def _reconcile_citations(citations: List[_CitationSchema], verified: Dict[str, bool]) -> List[Citation]:
    result: List[Citation] = []
    for c in citations:
        if verified.get(c.case_name) is False:
            continue  # never surface a citation that doesn't exist in the KB
        result.append(
            Citation(case_name=c.case_name, citation_string=c.citation_string, court=c.court, url=c.url)
        )
    return result


def _final_confidence(model_confidence: float, integrity_notes: List[str], state: AgentState) -> float:
    confidence = max(0.0, min(1.0, model_confidence))
    if integrity_notes:
        confidence *= 0.85  # a vacated/superseded authority in the mix warrants caution
    if not state.get("retrieved_chunks"):
        confidence = min(confidence, 0.3)
    return round(confidence, 2)
