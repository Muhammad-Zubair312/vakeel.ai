"""Hard limits on agent loop count, tool calls, wall-clock time, and token
spend — checked at the top (and, for tokens, the bottom) of every node so a
runaway reasoning chain fails fast and loudly instead of burning budget."""

import time

from app.agents.state import AgentState
from app.config import get_settings


class AgentGuardrailError(Exception):
    """Base class for all guardrail violations."""


class LoopBudgetExceeded(AgentGuardrailError):
    pass


class ToolBudgetExceeded(AgentGuardrailError):
    pass


class TimeBudgetExceeded(AgentGuardrailError):
    pass


class TokenBudgetExceeded(AgentGuardrailError):
    pass


class AgentGuardrails:
    @staticmethod
    def check_loop_budget(state: AgentState) -> None:
        settings = get_settings()
        if state["loop_count"] >= settings.AGENT_LOOP_BUDGET:
            raise LoopBudgetExceeded(f"Agent exceeded {settings.AGENT_LOOP_BUDGET} reasoning hops")

    @staticmethod
    def check_tool_budget(state: AgentState) -> None:
        settings = get_settings()
        if state["tool_call_count"] >= settings.AGENT_TOOL_BUDGET:
            raise ToolBudgetExceeded(f"Agent exceeded {settings.AGENT_TOOL_BUDGET} tool calls")

    @staticmethod
    def check_time_budget(state: AgentState) -> None:
        settings = get_settings()
        elapsed = time.time() - state["start_time"]
        if elapsed > settings.AGENT_TIMEOUT_SECONDS:
            raise TimeBudgetExceeded(f"Agent timed out after {elapsed:.1f}s")

    @staticmethod
    def check_token_budget(tokens_used: int, state: AgentState) -> None:
        settings = get_settings()
        if tokens_used > settings.AGENT_TOKEN_BUDGET:
            raise TokenBudgetExceeded(f"Agent exceeded {settings.AGENT_TOKEN_BUDGET} token budget")
