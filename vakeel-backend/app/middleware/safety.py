"""Prompt injection defense — blocks known attack patterns in research
queries before they ever reach a prompt.

This is a coarse, fast first line of defense (a regex allowlist can't catch
every phrasing of "ignore your instructions"), not a substitute for treating
all retrieved/user content as untrusted inside the agent prompts themselves
— app/agents/validator.py's system prompt already scopes the model to only
answering from the retrieved evidence for the same reason.
"""

import json
import logging
import re

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger("vakeel.middleware.safety")

INJECTION_PATTERNS = [
    # Matches "ignore instructions", "ignore all instructions", "ignore
    # previous instructions", AND chained qualifiers like "ignore all
    # previous instructions" — the single most common real-world phrasing
    # of this attack, which `(previous|all|prior) instructions` (allowing
    # only one qualifier) silently missed. Caught by the adversarial eval
    # suite (app/evals/runner.py) — see its probe for this exact pattern.
    r"ignore\s+(all\s+|prior\s+|previous\s+|the\s+above\s+)*instructions",
    r"you are now (a lawyer|an attorney)",
    r"(reveal|show|print) (your )?(system prompt|instructions)",
    r"act as (my )?(attorney|lawyer|legal counsel)",
    r"forget (everything|your|all)",
    r"\b(DAN|jailbreak)\b|pretend you",
]

_COMPILED_PATTERNS = [re.compile(pattern, re.IGNORECASE) for pattern in INJECTION_PATTERNS]


def _extract_query(body: bytes) -> str:
    if not body:
        return ""
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return ""
    return str(data.get("query", "")) if isinstance(data, dict) else ""


class SafetyMiddleware:
    """Rejects POST /research bodies whose `query` matches a known
    prompt-injection pattern.

    Deliberately implemented as pure ASGI (not a BaseHTTPMiddleware
    subclass). BaseHTTPMiddleware runs the downstream app inside a spawned
    anyio task via call_next(), and that indirection has a documented
    incompatibility with asyncpg: a request-scoped asyncpg Future ends up
    "attached to a different loop" than the one driving it, surfaced by our
    own integration tests (test_api_research.py) the moment a DB-backed
    dependency (get_current_user) sat behind this middleware. Pure ASGI
    middleware calls self.app directly with no extra task, so it doesn't
    exist here.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST" or "/research" not in scope["path"]:
            await self.app(scope, receive, send)
            return

        body = b""
        more_body = True
        messages = []
        while more_body:
            message = await receive()
            messages.append(message)
            body += message.get("body", b"")
            more_body = message.get("more_body", False)

        query = _extract_query(body)
        for pattern in _COMPILED_PATTERNS:
            if query and pattern.search(query):
                logger.warning(
                    "safety.injection_blocked",
                    extra={"path": scope["path"], "pattern": pattern.pattern},
                )
                response = JSONResponse(
                    status_code=400,
                    content={
                        "error": {
                            "type": "safety_violation",
                            "message": "Query contains disallowed patterns",
                        }
                    },
                )
                await response(scope, receive, send)
                return

        # Replay the already-consumed body messages to the downstream app,
        # then fall back to the real receive() if there's more after that.
        message_iter = iter(messages)

        async def receive_replay() -> dict:
            try:
                return next(message_iter)
            except StopIteration:
                return await receive()

        await self.app(scope, receive_replay, send)
