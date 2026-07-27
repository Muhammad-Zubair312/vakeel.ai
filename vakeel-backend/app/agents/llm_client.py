"""Centralized DeepSeek LLM client. All three agents call through here — no
direct `openai` client construction anywhere else in app/agents/.

DeepSeek's API is OpenAI-compatible, so we use the `openai` SDK pointed at
DeepSeek's base_url rather than a dedicated DeepSeek SDK.

Note on `deepseek-v4-pro` (reasoner): unlike `deepseek-v4-flash`, it does not accept
`temperature`, `top_p`, presence/frequency penalties, or `response_format`
(JSON mode) — the API rejects/ignores them. call_llm() only forwards those
params when model_tier == "deepseek-v4-flash" (mapped to deepseek-v4-flash); callers
using the reasoner tier for structured output must parse JSON out of prose
themselves (see app/agents/validator.py's _extract_json for that fallback).
DeepSeek also returns a separate `reasoning_content` field on reasoner responses
(its chain-of-thought) — this client doesn't surface it, since nothing here
consumes it yet.
"""

import asyncio
import logging
from typing import Any, Dict, Optional

from openai import (
    APIConnectionError,
    APIStatusError,
    AsyncOpenAI,
    RateLimitError,
)

from app.config import Settings, get_settings

logger = logging.getLogger("vakeel.agents.llm_client")

_MODEL_TIER_TO_MODEL = {
    "deepseek-v4-flash": "deepseek-v4-flash",      # fast/cheap tier → deepseek-v4-flash
    "deepseek-v4-pro": "deepseek-v4-pro",    # deep reasoning tier → deepseek-v4-pro
}

_MAX_RETRIES = 3
_INITIAL_BACKOFF_SECONDS = 1.0
# Both deepseek-v4-flash and deepseek-v4-pro are reasoner models — they emit
# a reasoning_content chain-of-thought before the final answer content. The
# token budget must cover BOTH, otherwise the model exhausts it in reasoning
# and returns empty content. 8192 gives ample room for complex legal queries.
_DEFAULT_MAX_TOKENS = 8192

_client: Optional[AsyncOpenAI] = None


def get_deepseek_client(settings: Optional[Settings] = None) -> AsyncOpenAI:
    """Process-wide singleton — safe to share across requests since the
    client itself is stateless (per-call auth header, no session state)."""
    global _client
    if _client is None:
        settings = settings or get_settings()
        _client = AsyncOpenAI(api_key=settings.DEEPSEEK_API_KEY, base_url=settings.DEEPSEEK_BASE_URL)
    return _client


async def call_llm(
    prompt: str,
    model_tier: str,
    system_prompt: Optional[str] = None,
    response_format: Optional[Dict[str, Any]] = None,
    temperature: float = 0.0,
    max_tokens: int = _DEFAULT_MAX_TOKENS,
    settings: Optional[Settings] = None,
) -> Dict[str, Any]:
    """Call DeepSeek and return {"content", "input_tokens", "output_tokens", "model"}.

    model_tier: "deepseek-v4-flash" (fast/cheap) | "deepseek-v4-pro" (R1, deep
    multi-hop reasoning). Retries on rate limits, connection errors, and 5xx;
    a non-429 4xx is treated as non-retryable and raised immediately.
    """
    model = _MODEL_TIER_TO_MODEL.get(model_tier)
    if model is None:
        raise ValueError(f"Unknown model_tier: {model_tier!r}")

    client = get_deepseek_client(settings)

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    kwargs: Dict[str, Any] = {"model": model, "messages": messages, "max_tokens": max_tokens}
    # deepseek-v4-flash supports temperature and JSON response_format;
    # deepseek-v4-pro (reasoner) does not — omit those params for it.
    if model == "deepseek-v4-flash":
        kwargs["temperature"] = temperature
        if response_format:
            kwargs["response_format"] = response_format

    backoff = _INITIAL_BACKOFF_SECONDS
    last_exc: Optional[Exception] = None

    for attempt in range(1, _MAX_RETRIES + 1):
        try:
            response = await client.chat.completions.create(**kwargs)

            # Guard: openai SDK types choices as a list that could be empty.
            if not response.choices:
                raise ValueError("DeepSeek returned an empty choices list")
            choice = response.choices[0]

            content = choice.message.content or ""
            # Both deepseek-v4-flash and deepseek-v4-pro are reasoner models.
            # They emit a reasoning_content chain-of-thought before their final
            # answer in content. If content is empty (token budget exhausted
            # before the model finished reasoning), fall back to reasoning_content
            # so agents never silently receive a blank response.
            if not content:
                content = getattr(choice.message, "reasoning_content", None) or ""

            # Guard: usage is typed as Optional by the SDK — handle None safely.
            usage = response.usage
            input_tokens = usage.prompt_tokens if usage is not None else 0
            output_tokens = usage.completion_tokens if usage is not None else 0

            return {
                "content": content,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "model": model,
            }
        except RateLimitError as exc:
            last_exc = exc
            logger.warning("llm_client.rate_limited", extra={"attempt": attempt, "model": model})
        except APIConnectionError as exc:
            last_exc = exc
            logger.warning(
                "llm_client.connection_error",
                extra={"attempt": attempt, "model": model, "error": str(exc)},
            )
        except APIStatusError as exc:
            last_exc = exc
            if exc.status_code < 500 and exc.status_code != 429:
                raise  # non-retryable client error (4xx other than 429)
            logger.warning(
                "llm_client.server_error", extra={"attempt": attempt, "status": exc.status_code}
            )

        if attempt < _MAX_RETRIES:
            await asyncio.sleep(backoff)
            backoff *= 2

    assert last_exc is not None
    raise last_exc
