"""FastAPI application factory."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

import chromadb
import redis.asyncio as redis
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from neo4j import AsyncGraphDatabase

from app.api import auth, billing, citations, history, research, websocket
from app.config import get_settings
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.safety import SafetyMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.secrets_provider import load_secrets_into_env

logger = logging.getLogger("vakeel")

load_secrets_into_env()  # no-op unless SECRETS_PROVIDER is set — see that module
settings = get_settings()

API_V1_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # --- Startup: connect Neo4j, ChromaDB, Redis ---
    app.state.neo4j_driver = AsyncGraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD),
        max_connection_pool_size=settings.NEO4J_MAX_CONNECTION_POOL_SIZE,
    )
    app.state.chroma_client = await chromadb.AsyncHttpClient(
        host=settings.CHROMA_HOST, port=settings.CHROMA_PORT
    )
    app.state.redis_client = redis.from_url(
        settings.REDIS_URL, decode_responses=True, max_connections=settings.REDIS_MAX_CONNECTIONS
    )

    logger.info("vakeel.startup", extra={"environment": settings.ENVIRONMENT})

    yield

    # --- Shutdown ---
    await app.state.neo4j_driver.close()
    await app.state.redis_client.aclose()
    logger.info("vakeel.shutdown")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        debug=settings.DEBUG,
        lifespan=lifespan,
    )

    # Middleware executes in reverse registration order (last added runs
    # first), so CORS ends up outermost of the original three — it needs to
    # handle preflight OPTIONS requests before Safety/RateLimit ever see
    # them. SecurityHeaders is added last of all so it wraps everything,
    # including 400/429 responses Safety/RateLimit short-circuit before
    # CORS or the app ever run.
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(SafetyMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityHeadersMiddleware)

    # --- Routers ---
    app.include_router(auth.router, prefix=API_V1_PREFIX)
    app.include_router(research.router, prefix=API_V1_PREFIX)
    app.include_router(history.router, prefix=API_V1_PREFIX)
    app.include_router(citations.router, prefix=API_V1_PREFIX)
    app.include_router(billing.router, prefix=API_V1_PREFIX)
    app.include_router(websocket.router, prefix=API_V1_PREFIX)

    # --- Exception handlers ---
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"type": "http_error", "message": exc.detail}},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"error": {"type": "validation_error", "message": exc.errors()}},
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("vakeel.unhandled_exception", exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": {"type": "internal_error", "message": "An unexpected error occurred."}},
        )

    # --- Health check ---
    @app.get("/health", tags=["health"])
    async def health_check(request: Request) -> dict:
        checks: dict[str, str] = {}

        try:
            await request.app.state.neo4j_driver.verify_connectivity()
            checks["neo4j"] = "ok"
        except Exception as exc:  # noqa: BLE001
            checks["neo4j"] = f"error: {exc}"

        try:
            await request.app.state.redis_client.ping()
            checks["redis"] = "ok"
        except Exception as exc:  # noqa: BLE001
            checks["redis"] = f"error: {exc}"

        try:
            await request.app.state.chroma_client.heartbeat()
            checks["chromadb"] = "ok"
        except Exception as exc:  # noqa: BLE001
            checks["chromadb"] = f"error: {exc}"

        overall_ok = all(v == "ok" for v in checks.values())
        return {"status": "ok" if overall_ok else "degraded", "checks": checks}

    return app


app = create_app()
