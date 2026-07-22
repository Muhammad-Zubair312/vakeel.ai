"""Per-tenant rate limiting using a Redis sliding-window log.

Two layers:
- Burst: RATE_LIMIT_PER_MINUTE requests/minute per firm — hard 429. This is
  the layer this middleware actually enforces.
- Monthly soft warning: once a firm crosses RATE_LIMIT_SOFT_WARNING_THRESHOLD
  (default 80%) of its monthly quota, responses carry an
  X-RateLimit-Warning header. The monthly HARD limit itself is already
  enforced by app.dependencies.check_query_limit at the endpoint level (it
  gets a clean DB session via FastAPI's DI); middleware only adds the
  early-warning header via a lightweight read here.

Only applies to POST /research — the resource-intensive, LLM-backed
endpoint this exists to protect.
"""

import logging
import time
import uuid
from typing import Optional

from jose import JWTError, jwt
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import Settings, get_settings
from app.models.database import Firm, SubscriptionTier, get_db

logger = logging.getLogger("vakeel.middleware.rate_limit")

_BURST_KEY_PREFIX = "ratelimit:burst"
_BURST_WINDOW_SECONDS = 60


class RateLimitMiddleware:
    """Pure ASGI (not BaseHTTPMiddleware) for the same reason as
    SafetyMiddleware — see its docstring. BaseHTTPMiddleware's call_next()
    task-group indirection is incompatible with asyncpg-backed dependencies
    running downstream."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST" or "/research" not in scope["path"]:
            await self.app(scope, receive, send)
            return

        settings = get_settings()
        firm_id = _extract_firm_id(scope, settings)

        if firm_id is None:
            # No/invalid bearer token — let it through; get_current_user
            # rejects it with a proper 401 downstream. Rate limiting an
            # already-doomed request just obscures the real error.
            await self.app(scope, receive, send)
            return

        redis_client = scope["app"].state.redis_client
        allowed = await _check_burst_limit(redis_client, firm_id, settings.RATE_LIMIT_PER_MINUTE)
        if not allowed:
            response = JSONResponse(
                status_code=429,
                content={"error": {"type": "rate_limited", "message": "Too many requests — slow down."}},
                headers={"Retry-After": str(_BURST_WINDOW_SECONDS)},
            )
            await response(scope, receive, send)
            return

        warning = await _soft_warning_text(scope["app"], firm_id, settings)

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start" and warning:
                headers = MutableHeaders(scope=message)
                headers["X-RateLimit-Warning"] = warning
            await send(message)

        await self.app(scope, receive, send_wrapper)


def _extract_firm_id(scope: Scope, settings: Settings) -> Optional[str]:
    headers = Headers(scope=scope)
    auth_header = headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header[len("Bearer ") :]
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        return None
    return payload.get("firm_id")


async def _check_burst_limit(redis_client, firm_id: str, limit: int) -> bool:
    """Sliding-window log via a Redis sorted set: score = request timestamp,
    evict anything older than the window, then check the remaining count."""
    key = f"{_BURST_KEY_PREFIX}:{firm_id}"
    now = time.time()
    window_start = now - _BURST_WINDOW_SECONDS

    await redis_client.zremrangebyscore(key, 0, window_start)
    count = await redis_client.zcard(key)

    if count >= limit:
        return False

    member = f"{now}:{uuid.uuid4().hex[:8]}"
    await redis_client.zadd(key, {member: now})
    await redis_client.expire(key, _BURST_WINDOW_SECONDS)
    return True


async def _soft_warning_text(app, firm_id: str, settings: Settings) -> Optional[str]:
    try:
        firm_uuid = uuid.UUID(firm_id)
    except ValueError:
        return None

    # Route through the same get_db dependency the rest of the request uses
    # (respecting app.dependency_overrides, e.g. in tests) rather than a
    # separate module-level engine/session — a second, independent source of
    # the same cross-event-loop asyncpg hazard SafetyMiddleware's docstring
    # describes, since that engine is a singleton created once at import
    # time and may be bound to a different loop than the current request.
    get_db_dep = app.dependency_overrides.get(get_db, get_db)
    db_gen = get_db_dep()
    try:
        session = await db_gen.__anext__()
        try:
            firm = await session.get(Firm, firm_uuid)
            if firm is None:
                return None

            limit = (
                settings.QUERIES_PER_MONTH_FIRM
                if firm.subscription_tier in (SubscriptionTier.FIRM, SubscriptionTier.ENTERPRISE)
                else settings.QUERIES_PER_MONTH_SOLO
            )
            if limit and firm.queries_this_month / limit >= settings.RATE_LIMIT_SOFT_WARNING_THRESHOLD:
                return f"{firm.queries_this_month}/{limit} monthly queries used"
            return None
        finally:
            await db_gen.aclose()
    except Exception as exc:  # noqa: BLE001 — a warning header is never worth failing the request over
        logger.warning("rate_limit.soft_warning_failed", extra={"error": str(exc)})
        return None
