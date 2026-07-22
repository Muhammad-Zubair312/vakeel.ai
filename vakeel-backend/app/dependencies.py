"""FastAPI dependency-injection providers."""

import logging
import uuid
from functools import lru_cache
from typing import Any, AsyncGenerator, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from langfuse import Langfuse
from neo4j import AsyncDriver
from neo4j import AsyncSession as Neo4jAsyncSession
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.models.database import Firm, SubscriptionTier, User, get_db

logger = logging.getLogger("vakeel.dependencies")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def get_redis_client(request: Request) -> Any:
    return request.app.state.redis_client


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    redis_client: Any = Depends(get_redis_client),
) -> User:
    """Decode the bearer JWT and return the corresponding active User."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if token is None:
        raise credentials_exception

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError as exc:
        raise credentials_exception from exc

    jti = payload.get("jti")
    if jti and await redis_client.exists(f"revoked_access:{jti}"):
        raise credentials_exception

    try:
        user_uuid = uuid.UUID(user_id)
    except ValueError as exc:
        raise credentials_exception from exc

    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise credentials_exception

    return user


async def get_current_firm(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Firm:
    """Resolve the Firm that the current user belongs to."""
    result = await db.execute(select(Firm).where(Firm.id == user.firm_id))
    firm = result.scalar_one_or_none()

    if firm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Firm not found for user"
        )

    return firm


async def check_query_limit(
    firm: Firm = Depends(get_current_firm),
    settings: Settings = Depends(get_settings),
) -> Firm:
    """Raise 429 if the firm has exceeded its monthly research-query quota."""
    limit = (
        settings.QUERIES_PER_MONTH_FIRM
        if firm.subscription_tier in (SubscriptionTier.FIRM, SubscriptionTier.ENTERPRISE)
        else settings.QUERIES_PER_MONTH_SOLO
    )

    if firm.queries_this_month >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Monthly query limit reached ({firm.queries_this_month}/{limit}). "
                "Upgrade your plan or wait until next billing cycle."
            ),
        )

    return firm


async def get_neo4j_session(request: Request) -> AsyncGenerator[Neo4jAsyncSession, None]:
    """Yield a Neo4j driver session scoped to the request."""
    driver = request.app.state.neo4j_driver
    session = driver.session()
    try:
        yield session
    finally:
        await session.close()


def get_neo4j_driver(request: Request) -> AsyncDriver:
    """Return the shared Neo4j driver — for callers (agent runtime,
    ContextGraphManager construction) that need the driver itself rather
    than a single request-scoped session."""
    return request.app.state.neo4j_driver


def get_chroma_client(request: Request) -> Any:
    return request.app.state.chroma_client


@lru_cache
def _langfuse_client() -> Langfuse:
    # get_settings() is itself lru_cached, so this stays argument-free
    # (Settings/BaseSettings instances aren't hashable, so they can't be
    # passed directly into an lru_cache-wrapped function).
    settings = get_settings()
    return Langfuse(
        secret_key=settings.LANGFUSE_SECRET_KEY,
        public_key=settings.LANGFUSE_PUBLIC_KEY,
        host=settings.LANGFUSE_HOST,
    )


def get_langfuse() -> Langfuse:
    """Return a cached Langfuse client for tracing agent calls."""
    return _langfuse_client()


def get_langfuse_safe() -> Optional[Langfuse]:
    """Like get_langfuse(), but never raises. Tracing must never be the
    reason a research request fails — endpoints that just want best-effort
    tracing should depend on this instead of get_langfuse()."""
    try:
        return _langfuse_client()
    except Exception as exc:  # noqa: BLE001
        logger.warning("dependencies.langfuse_unavailable", extra={"error": str(exc)})
        return None
