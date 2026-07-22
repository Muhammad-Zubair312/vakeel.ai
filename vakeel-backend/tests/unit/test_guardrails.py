"""Unit tests for AgentGuardrails (app/agents/guardrails.py) — one test per
budget-exceeded scenario, plus the negative (under-budget) case."""

import time

import pytest

from app.agents.guardrails import (
    AgentGuardrails,
    LoopBudgetExceeded,
    TimeBudgetExceeded,
    ToolBudgetExceeded,
    TokenBudgetExceeded,
)
from app.agents.state import new_agent_state
from app.config import get_settings

pytestmark = pytest.mark.unit


def _state(**overrides):
    state = new_agent_state(
        query="test query", firm_id="f", user_id="u", session_id="s", langfuse_trace_id="t"
    )
    state.update(overrides)
    return state


def test_loop_budget_exceeded_raises() -> None:
    settings = get_settings()
    state = _state(loop_count=settings.AGENT_LOOP_BUDGET)
    with pytest.raises(LoopBudgetExceeded):
        AgentGuardrails.check_loop_budget(state)


def test_loop_budget_not_exceeded_under_limit() -> None:
    state = _state(loop_count=0)
    AgentGuardrails.check_loop_budget(state)  # should not raise


def test_tool_budget_exceeded_raises() -> None:
    settings = get_settings()
    state = _state(tool_call_count=settings.AGENT_TOOL_BUDGET)
    with pytest.raises(ToolBudgetExceeded):
        AgentGuardrails.check_tool_budget(state)


def test_tool_budget_not_exceeded_under_limit() -> None:
    state = _state(tool_call_count=0)
    AgentGuardrails.check_tool_budget(state)  # should not raise


def test_time_budget_exceeded_raises() -> None:
    settings = get_settings()
    state = _state(start_time=time.time() - settings.AGENT_TIMEOUT_SECONDS - 5)
    with pytest.raises(TimeBudgetExceeded):
        AgentGuardrails.check_time_budget(state)


def test_time_budget_not_exceeded_when_recent() -> None:
    state = _state(start_time=time.time())
    AgentGuardrails.check_time_budget(state)  # should not raise


def test_token_budget_exceeded_raises() -> None:
    settings = get_settings()
    state = _state()
    with pytest.raises(TokenBudgetExceeded):
        AgentGuardrails.check_token_budget(settings.AGENT_TOKEN_BUDGET + 1, state)


def test_token_budget_not_exceeded_under_limit() -> None:
    state = _state()
    AgentGuardrails.check_token_budget(0, state)  # should not raise


def test_all_guardrail_errors_share_a_common_base() -> None:
    from app.agents.guardrails import AgentGuardrailError

    assert issubclass(LoopBudgetExceeded, AgentGuardrailError)
    assert issubclass(ToolBudgetExceeded, AgentGuardrailError)
    assert issubclass(TimeBudgetExceeded, AgentGuardrailError)
    assert issubclass(TokenBudgetExceeded, AgentGuardrailError)
