"""Planner agent — classifies the query, decomposes it into sub-tasks, and
selects the model tier the rest of the pipeline should use."""

import json
import logging
from typing import Any, Dict

from langchain_core.runnables import RunnableConfig

from app.agents.guardrails import AgentGuardrails
from app.agents.llm_client import call_llm
from app.agents.state import AgentState
from app.agents.tracing import log_span

logger = logging.getLogger("vakeel.agents.planner")

_VALID_QUERY_TYPES = {"h1b", "asylum", "family", "removal", "perm", "general", "out_of_scope"}
_VALID_MODEL_TIERS = {"deepseek-v4-flash", "deepseek-v4-pro"}

_OUT_OF_SCOPE_ANSWER = (
    "This question falls outside the scope of US immigration law research. "
    "Vakeel.ai specializes exclusively in immigration topics such as asylum, H-1B visas, "
    "removal proceedings, family-based petitions, and PERM labor certification. "
    "Please rephrase your question to focus on an immigration law issue."
)

_SYSTEM_PROMPT = """You are an immigration-law query planner. Classify the \
user's research question and break it into 2-4 concrete sub-tasks a legal \
researcher would need to complete to answer it.

If the question is CLEARLY outside US immigration law (e.g. medical malpractice, \
criminal law, real estate, corporate law, tax law), set query_type to "out_of_scope" \
and sub_tasks to ["n/a"].

Respond with ONLY a JSON object — no prose, no markdown fences:

{
  "query_type": "h1b | asylum | family | removal | perm | general | out_of_scope",
  "sub_tasks": ["string", ...],
  "model_tier": "deepseek-v4-flash | deepseek-v4-pro",
  "estimated_hops": integer
}

"sub_tasks" must have 2-4 items (or ["n/a"] for out_of_scope).

Model tier guidance:
- "deepseek-v4-flash": single-hop lookups, one statute/policy, straightforward comparisons.
- "deepseek-v4-pro": multi-hop reasoning, circuit splits, asylum particular-social-group
  analysis, or anything requiring weighing conflicting authorities."""


async def planner_node(state: AgentState, config: RunnableConfig) -> AgentState:
    AgentGuardrails.check_loop_budget(state)
    AgentGuardrails.check_time_budget(state)

    configurable = (config or {}).get("configurable", {})
    langfuse_client = configurable.get("langfuse_client")

    prompt = f"Visa category hint: {state.get('visa_category') or 'none provided'}\n\nQuery: {state['query']}"

    result = await call_llm(
        prompt=prompt,
        model_tier="deepseek-v4-flash",
        system_prompt=_SYSTEM_PROMPT,
        response_format={"type": "json_object"},
        temperature=0.0,
    )

    parsed = _parse_plan(result["content"], fallback_query=state["query"])

    new_token_count = state["token_count"] + result["input_tokens"] + result["output_tokens"]
    AgentGuardrails.check_token_budget(new_token_count, state)

    reasoning_step = {
        "step": len(state.get("reasoning_chain") or []) + 1,
        "action": "classify_and_plan",
        "finding": (
            f"Classified as {parsed['query_type']}; {len(parsed['sub_tasks'])} sub-task(s); "
            f"model_tier={parsed['model_tier']}"
        ),
        "confidence": 0.9,
    }

    # Early-exit for out-of-scope queries — set final_answer directly so the
    # orchestrator can skip retrieval and validation entirely, avoiding
    # unnecessary token spend and preventing the TokenBudgetExceeded error.
    out_of_scope_overrides: dict = {}
    if parsed["query_type"] == "out_of_scope":
        out_of_scope_overrides = {
            "final_answer": _OUT_OF_SCOPE_ANSWER,
            "draft_answer": _OUT_OF_SCOPE_ANSWER,
            "confidence": 0.0,
            "citations": [],
        }
        logger.info("planner.out_of_scope", extra={"query": state["query"]})

    new_state: AgentState = {
        **state,
        **out_of_scope_overrides,
        "query_type": parsed["query_type"],
        "sub_tasks": parsed["sub_tasks"],
        "model_tier": parsed["model_tier"],
        "loop_count": state["loop_count"] + 1,
        "token_count": new_token_count,
        "reasoning_chain": [*(state.get("reasoning_chain") or []), reasoning_step],
    }

    log_span(
        langfuse_client,
        state["langfuse_trace_id"],
        "planner",
        input_data={"query": state["query"], "visa_category": state.get("visa_category")},
        output_data={
            "query_type": parsed["query_type"],
            "model_tier": parsed["model_tier"],
            "sub_tasks": parsed["sub_tasks"],
        },
        metadata={"tokens": result["input_tokens"] + result["output_tokens"]},
    )

    return new_state


def _parse_plan(content: str, fallback_query: str) -> Dict[str, Any]:
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        logger.warning("planner.json_parse_failed", extra={"content": content[:200]})
        data = {}

    query_type = data.get("query_type") if data.get("query_type") in _VALID_QUERY_TYPES else "general"

    sub_tasks = data.get("sub_tasks")
    if not isinstance(sub_tasks, list) or not sub_tasks:
        sub_tasks = [fallback_query]

    model_tier = data.get("model_tier") if data.get("model_tier") in _VALID_MODEL_TIERS else "deepseek-v4-flash"

    return {"query_type": query_type, "sub_tasks": [str(t) for t in sub_tasks[:4]], "model_tier": model_tier}
