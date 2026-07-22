"""VakeelObservability — typed wrapper over the Langfuse SDK: a root trace
per research query, a span per agent node, per-LLM-call and per-tool-call
logging nested under those spans, and score writes from the eval runner.

Section 3's app/agents/tracing.py already has a minimal fire-and-forget
log_span() used inline by the Planner/Retriever/Validator nodes — this is
the fuller, class-based API this section calls for, built on the same
underlying Langfuse client construction as app.dependencies.get_langfuse /
get_langfuse_safe so there's exactly one place a Langfuse client gets
constructed with real credentials. Wiring the agent nodes over to this
class instead of tracing.py's log_span is a reasonable follow-up, not done
here to avoid touching already-tested Section 3 code in this section.
"""

import json
import logging
from typing import Any, Dict, Optional

from langfuse import Langfuse

from app.config import Settings, get_settings

logger = logging.getLogger("vakeel.observability.langfuse")


def _is_json_safe(value: Any) -> bool:
    try:
        json.dumps(value)
        return True
    except (TypeError, ValueError):
        return False


class VakeelObservability:
    def __init__(self, settings: Optional[Settings] = None, client: Optional[Langfuse] = None):
        self._settings = settings or get_settings()
        self.client = client or Langfuse(
            secret_key=self._settings.LANGFUSE_SECRET_KEY,
            public_key=self._settings.LANGFUSE_PUBLIC_KEY,
            host=self._settings.LANGFUSE_HOST,
        )

    def trace_research_query(self, query_id: str, firm_id: str, visa_category: Optional[str]) -> Optional[Any]:
        """Create the root trace for a research query. Attach every span for
        this query's Planner/Retriever/Validator run to it via
        span_agent_step() below."""
        try:
            return self.client.trace(
                id=query_id,
                name="research_query",
                metadata={"firm_id": firm_id, "visa_category": visa_category},
                tags=[visa_category] if visa_category else [],
            )
        except Exception as exc:  # noqa: BLE001 — tracing must never break the caller
            logger.warning("observability.trace_failed", extra={"query_id": query_id, "error": str(exc)})
            return None

    def span_agent_step(self, trace: Optional[Any], step_name: str, model: str, input: Dict[str, Any]) -> Optional[Any]:
        """Create a span for one agent node (planner/retriever/validator)."""
        if trace is None:
            return None
        try:
            return trace.span(name=step_name, metadata={"model": model}, input=input)
        except Exception as exc:  # noqa: BLE001
            logger.warning("observability.span_failed", extra={"step": step_name, "error": str(exc)})
            return None

    def log_llm_call(
        self,
        span: Optional[Any],
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: float,
        cost_usd: float,
    ) -> None:
        """Log one LLM call with cost/latency attribution, nested under `span`."""
        if span is None:
            return
        try:
            span.generation(
                name="llm_call",
                model=model,
                usage={"input": prompt_tokens, "output": completion_tokens, "unit": "TOKENS"},
                metadata={"latency_ms": latency_ms, "cost_usd": cost_usd},
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("observability.log_llm_call_failed", extra={"model": model, "error": str(exc)})

    def log_tool_call(
        self, span: Optional[Any], tool_name: str, args: Dict[str, Any], result: Any, latency_ms: float
    ) -> None:
        """Log a tool invocation, nested under `span`."""
        if span is None:
            return
        try:
            span.span(
                name=f"tool:{tool_name}",
                input=args,
                output=result if _is_json_safe(result) else str(result),
                metadata={"latency_ms": latency_ms},
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("observability.log_tool_call_failed", extra={"tool": tool_name, "error": str(exc)})

    def score_response(self, trace_id: str, score_name: str, value: float, comment: Optional[str] = None) -> None:
        """Attach a quality score to a trace — used by the eval runner to
        write golden-set/judge results back onto the original trace."""
        try:
            self.client.score(trace_id=trace_id, name=score_name, value=value, comment=comment)
        except Exception as exc:  # noqa: BLE001
            logger.warning("observability.score_failed", extra={"trace_id": trace_id, "error": str(exc)})

    def flush(self) -> None:
        try:
            self.client.flush()
        except Exception as exc:  # noqa: BLE001
            logger.warning("observability.flush_failed", extra={"error": str(exc)})
