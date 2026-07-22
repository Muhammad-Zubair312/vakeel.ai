"""Minimal Langfuse span logging shared by the three agent nodes.

A full observability layer (app/observability/) is a later section; this is
just enough structured tracing to satisfy "log to Langfuse" per node without
taking a dependency on that not-yet-built module. Follows the same
fire-and-forget, never-break-the-caller pattern already used in
app/ingestion/pipeline.py's _log_to_langfuse.
"""

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger("vakeel.agents.tracing")


def log_span(
    langfuse_client: Optional[Any],
    trace_id: str,
    name: str,
    input_data: Dict[str, Any],
    output_data: Dict[str, Any],
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    if langfuse_client is None:
        return
    try:
        langfuse_client.trace(id=trace_id).span(
            name=name, input=input_data, output=output_data, metadata=metadata or {}
        )
    except Exception as exc:  # noqa: BLE001 — tracing must never break the agent
        logger.warning("tracing.log_span_failed", extra={"name": name, "error": str(exc)})
