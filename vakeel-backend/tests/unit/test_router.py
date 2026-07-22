"""Unit tests for the DeepSeek model-tier routing in app/agents/llm_client.py.

There is no standalone app/llm/router.py in this codebase — Section 3
routed "simple/standard -> deepseek-chat, complex -> deepseek-reasoner"
directly through call_llm()'s model_tier parameter (the tier itself is
chosen by the Planner; see app/agents/planner.py). This file tests that
routing layer: which OpenAI-compatible model string each tier maps to, and
the DeepSeek-specific parameter constraints (deepseek-reasoner rejects
temperature/response_format) documented in llm_client.py's module docstring.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from openai import APIStatusError, RateLimitError

from app.agents.llm_client import _MODEL_TIER_TO_MODEL, call_llm, get_deepseek_client

pytestmark = pytest.mark.unit


def _make_response(content: str = "ok", prompt_tokens: int = 10, completion_tokens: int = 5):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
    )


def test_model_tier_mapping_is_exact() -> None:
    assert _MODEL_TIER_TO_MODEL == {"deepseek-chat": "deepseek-chat", "deepseek-reasoner": "deepseek-reasoner"}


async def test_unknown_model_tier_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Unknown model_tier"):
        await call_llm(prompt="hi", model_tier="gpt-4")


async def test_deepseek_chat_forwards_temperature_and_response_format(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(return_value=_make_response()))))
    monkeypatch.setattr("app.agents.llm_client.get_deepseek_client", lambda settings=None: mock_client)

    await call_llm(
        prompt="hi", model_tier="deepseek-chat", temperature=0.3, response_format={"type": "json_object"}
    )

    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert kwargs["model"] == "deepseek-chat"
    assert kwargs["temperature"] == 0.3
    assert kwargs["response_format"] == {"type": "json_object"}


async def test_deepseek_reasoner_omits_temperature_and_response_format(monkeypatch: pytest.MonkeyPatch) -> None:
    """deepseek-reasoner (R1) doesn't accept temperature or JSON mode —
    call_llm must not forward them even if the caller passed values."""
    mock_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(return_value=_make_response()))))
    monkeypatch.setattr("app.agents.llm_client.get_deepseek_client", lambda settings=None: mock_client)

    await call_llm(
        prompt="hi", model_tier="deepseek-reasoner", temperature=0.3, response_format={"type": "json_object"}
    )

    kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert kwargs["model"] == "deepseek-reasoner"
    assert "temperature" not in kwargs
    assert "response_format" not in kwargs


async def test_call_llm_includes_system_prompt_when_given(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(return_value=_make_response()))))
    monkeypatch.setattr("app.agents.llm_client.get_deepseek_client", lambda settings=None: mock_client)

    await call_llm(prompt="user question", model_tier="deepseek-chat", system_prompt="you are a helpful assistant")

    messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
    assert messages[0] == {"role": "system", "content": "you are a helpful assistant"}
    assert messages[1] == {"role": "user", "content": "user question"}


async def test_call_llm_returns_usage_and_content(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(return_value=_make_response("hello", 12, 34))))
    )
    monkeypatch.setattr("app.agents.llm_client.get_deepseek_client", lambda settings=None: mock_client)

    result = await call_llm(prompt="hi", model_tier="deepseek-chat")

    assert result == {"content": "hello", "input_tokens": 12, "output_tokens": 34, "model": "deepseek-chat"}


async def test_call_llm_retries_on_rate_limit_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    request = SimpleNamespace(method="POST", url="https://api.deepseek.com/v1/chat/completions")
    rate_limit_error = RateLimitError("rate limited", response=SimpleNamespace(request=request, status_code=429, headers={}), body=None)

    create_mock = AsyncMock(side_effect=[rate_limit_error, _make_response()])
    mock_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create_mock)))
    monkeypatch.setattr("app.agents.llm_client.get_deepseek_client", lambda settings=None: mock_client)
    monkeypatch.setattr("app.agents.llm_client.asyncio.sleep", AsyncMock())  # don't actually wait in tests

    result = await call_llm(prompt="hi", model_tier="deepseek-chat")

    assert result["content"] == "ok"
    assert create_mock.call_count == 2


async def test_call_llm_does_not_retry_non_429_client_error(monkeypatch: pytest.MonkeyPatch) -> None:
    request = SimpleNamespace(method="POST", url="https://api.deepseek.com/v1/chat/completions")
    bad_request = APIStatusError(
        "bad request", response=SimpleNamespace(request=request, status_code=400, headers={}), body=None
    )

    create_mock = AsyncMock(side_effect=bad_request)
    mock_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create_mock)))
    monkeypatch.setattr("app.agents.llm_client.get_deepseek_client", lambda settings=None: mock_client)

    with pytest.raises(APIStatusError):
        await call_llm(prompt="hi", model_tier="deepseek-chat")

    assert create_mock.call_count == 1  # no retry on a non-429 4xx


def test_get_deepseek_client_is_a_singleton(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.agents.llm_client as llm_client_mod

    monkeypatch.setattr(llm_client_mod, "_client", None)
    first = get_deepseek_client()
    second = get_deepseek_client()
    assert first is second
