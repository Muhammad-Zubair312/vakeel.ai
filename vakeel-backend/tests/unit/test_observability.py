"""Unit tests for VakeelObservability (app/observability/langfuse.py).
client is injected directly via the constructor's `client=` override, so no
real Langfuse SDK client is ever built."""

from unittest.mock import MagicMock

import pytest

from app.observability.langfuse import VakeelObservability

pytestmark = pytest.mark.unit


@pytest.fixture
def mock_client() -> MagicMock:
    return MagicMock()


@pytest.fixture
def obs(mock_client: MagicMock) -> VakeelObservability:
    return VakeelObservability(settings=MagicMock(), client=mock_client)


def test_trace_research_query_calls_client_trace(obs: VakeelObservability, mock_client: MagicMock) -> None:
    mock_client.trace.return_value = "trace-object"
    result = obs.trace_research_query("query-1", "firm-1", "H-1B")

    assert result == "trace-object"
    mock_client.trace.assert_called_once()
    kwargs = mock_client.trace.call_args.kwargs
    assert kwargs["id"] == "query-1"
    assert kwargs["tags"] == ["H-1B"]


def test_trace_research_query_no_tag_when_no_visa_category(obs: VakeelObservability, mock_client: MagicMock) -> None:
    obs.trace_research_query("query-1", "firm-1", None)
    assert mock_client.trace.call_args.kwargs["tags"] == []


def test_trace_research_query_swallows_exception(obs: VakeelObservability, mock_client: MagicMock) -> None:
    mock_client.trace.side_effect = RuntimeError("langfuse is down")
    result = obs.trace_research_query("query-1", "firm-1", "H-1B")
    assert result is None


def test_span_agent_step_returns_none_when_trace_is_none(obs: VakeelObservability) -> None:
    assert obs.span_agent_step(None, "planner", "deepseek-chat", {}) is None


def test_span_agent_step_calls_trace_span(obs: VakeelObservability) -> None:
    trace = MagicMock()
    trace.span.return_value = "span-object"

    result = obs.span_agent_step(trace, "planner", "deepseek-chat", {"query": "test"})

    assert result == "span-object"
    trace.span.assert_called_once_with(name="planner", metadata={"model": "deepseek-chat"}, input={"query": "test"})


def test_span_agent_step_swallows_exception(obs: VakeelObservability) -> None:
    trace = MagicMock()
    trace.span.side_effect = RuntimeError("boom")
    assert obs.span_agent_step(trace, "planner", "deepseek-chat", {}) is None


def test_log_llm_call_noop_when_span_is_none(obs: VakeelObservability) -> None:
    obs.log_llm_call(None, "deepseek-chat", 100, 50, 250.0, 0.001)  # must not raise


def test_log_llm_call_calls_span_generation(obs: VakeelObservability) -> None:
    span = MagicMock()
    obs.log_llm_call(span, "deepseek-chat", 100, 50, 250.0, 0.001)

    span.generation.assert_called_once()
    kwargs = span.generation.call_args.kwargs
    assert kwargs["usage"] == {"input": 100, "output": 50, "unit": "TOKENS"}


def test_log_llm_call_swallows_exception(obs: VakeelObservability) -> None:
    span = MagicMock()
    span.generation.side_effect = RuntimeError("boom")
    obs.log_llm_call(span, "deepseek-chat", 100, 50, 250.0, 0.001)  # must not raise


def test_log_tool_call_noop_when_span_is_none(obs: VakeelObservability) -> None:
    obs.log_tool_call(None, "search_bia_decisions", {}, {}, 10.0)  # must not raise


def test_log_tool_call_passes_json_safe_result_verbatim(obs: VakeelObservability) -> None:
    span = MagicMock()
    obs.log_tool_call(span, "search_bia_decisions", {"query": "x"}, {"count": 3}, 10.0)

    kwargs = span.span.call_args.kwargs
    assert kwargs["output"] == {"count": 3}


def test_log_tool_call_stringifies_non_json_safe_result(obs: VakeelObservability) -> None:
    span = MagicMock()

    class _NotJsonSafe:
        def __str__(self) -> str:
            return "not-json-safe-repr"

    obs.log_tool_call(span, "search_bia_decisions", {}, _NotJsonSafe(), 10.0)

    kwargs = span.span.call_args.kwargs
    assert kwargs["output"] == "not-json-safe-repr"


def test_log_tool_call_swallows_exception(obs: VakeelObservability) -> None:
    span = MagicMock()
    span.span.side_effect = RuntimeError("boom")
    obs.log_tool_call(span, "search_bia_decisions", {}, {}, 10.0)  # must not raise


def test_score_response_calls_client_score(obs: VakeelObservability, mock_client: MagicMock) -> None:
    obs.score_response("trace-1", "citation_accuracy", 0.9, comment="looks right")
    mock_client.score.assert_called_once_with(trace_id="trace-1", name="citation_accuracy", value=0.9, comment="looks right")


def test_score_response_swallows_exception(obs: VakeelObservability, mock_client: MagicMock) -> None:
    mock_client.score.side_effect = RuntimeError("boom")
    obs.score_response("trace-1", "citation_accuracy", 0.9)  # must not raise


def test_flush_calls_client_flush(obs: VakeelObservability, mock_client: MagicMock) -> None:
    obs.flush()
    mock_client.flush.assert_called_once()


def test_flush_swallows_exception(obs: VakeelObservability, mock_client: MagicMock) -> None:
    mock_client.flush.side_effect = RuntimeError("boom")
    obs.flush()  # must not raise
