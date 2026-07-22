"""Security response headers, applied to every response.

Pure ASGI (not BaseHTTPMiddleware) for the same reason as SafetyMiddleware
and RateLimitMiddleware — see SafetyMiddleware's docstring. BaseHTTPMiddleware's
call_next() task-group indirection is incompatible with asyncpg-backed
dependencies running downstream, and this middleware wraps literally every
request, so it can't be the exception.
"""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "1; mode=block",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    # This is a JSON API, not an HTML-serving app, so 'self' has no real
    # script/style surface to restrict beyond the default-src fallback — the
    # one exception is /docs and /redoc (Swagger/ReDoc UI), which load their
    # JS/CSS from a CDN and will be broken by this CSP. Restrict or disable
    # those routes in production rather than loosening this policy.
    "Content-Security-Policy": "default-src 'self'",
}


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in _HEADERS.items():
                    headers[name] = value
            await send(message)

        await self.app(scope, receive, send_wrapper)
