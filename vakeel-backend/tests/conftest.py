"""Shared pytest fixtures for the whole suite.

Env vars are set *before* any `app.*` import — several modules construct a
Settings() at import time or on first get_settings() call (e.g.
app/models/database.py builds the async engine at module import), so this
must run first. pytest.ini's `pythonpath = .` handles making `app` and
`tests.fixtures` importable without a conftest-level sys.path hack.
"""

import os

os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault(
    "DATABASE_URL", os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://vakeel:vakeel@localhost:55432/vakeel_test")
)
os.environ.setdefault("NEO4J_URI", "bolt://localhost:7687")
os.environ.setdefault("NEO4J_USERNAME", "neo4j")
os.environ.setdefault("NEO4J_PASSWORD", "test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("GOOGLE_API_KEY", "test-google-key")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-anthropic-key")
os.environ.setdefault("DEEPSEEK_API_KEY", "test-deepseek-key")
os.environ.setdefault("LANGFUSE_SECRET_KEY", "test-langfuse-secret")
os.environ.setdefault("LANGFUSE_PUBLIC_KEY", "test-langfuse-public")

from typing import AsyncGenerator  # noqa: E402

import httpx  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine  # noqa: E402

from app.config import Settings, get_settings  # noqa: E402
from app.models.database import Base, Firm, SubscriptionTier, User, UserRole  # noqa: E402
from tests.fixtures.fake_infra import FakeChromaClient, FakeChromaCollection, FakeEmbeddings, FakeRedis  # noqa: E402
from tests.fixtures.fake_neo4j import FakeDriver  # noqa: E402


@pytest.fixture(scope="session")
def settings() -> Settings:
    return get_settings()


# ----------------------------------------------------------------------
# Real Postgres — integration tests need actual UUID/JSONB/ARRAY/ENUM
# columns, which SQLite can't faithfully emulate. Point TEST_DATABASE_URL
# at a throwaway database (see .github/workflows/test.yml for how CI
# provisions one as a service container).
# ----------------------------------------------------------------------


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def _db_schema() -> AsyncGenerator[None, None]:
    """Create every table once per test session, drop them at the end.
    Uses its own short-lived engine, never shared with per-test fixtures —
    a schema-setup connection surviving into request-handling code is
    exactly the cross-loop scenario db_engine below avoids.

    Pinned to loop_scope="session" explicitly (pytest-asyncio requires a
    session-scoped fixture to declare a matching loop scope). Every OTHER
    fixture here is left at the default function-scoped loop, matching
    pytest-asyncio's test-function loop scope default (which does NOT
    follow asyncio_default_fixture_loop_scope) — a mismatch there is what
    produced asyncpg's "Future ... attached to a different loop" error:
    fixture-created connections lived on the session loop while the test
    body executing the request ran on its own per-test loop."""
    engine = create_async_engine(get_settings().DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_engine(_db_schema: None) -> AsyncGenerator[AsyncEngine, None]:
    """Function-scoped so this engine's connections are always created and
    consumed within the SAME test's event loop. A session-scoped engine
    whose connections later get used from inside request-handling code
    (which Starlette's BaseHTTPMiddleware runs in a nested anyio task
    group — see SafetyMiddleware/RateLimitMiddleware) triggers asyncpg's
    "Future ... attached to a different loop" RuntimeError.
    statement_cache_size=0 is an additional, commonly-cited mitigation for
    the same class of issue; test-only, not applied to the production
    engine in app/models/database.py."""
    engine = create_async_engine(get_settings().DATABASE_URL, connect_args={"statement_cache_size": 0})
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(bind=db_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    # Endpoints under test call db.commit() themselves, so a rollback alone
    # wouldn't undo committed rows — clear every table between tests instead.
    async with db_engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())


# ----------------------------------------------------------------------
# Fake infra: Neo4j, ChromaDB, embeddings, Redis
# ----------------------------------------------------------------------


@pytest.fixture
def mock_neo4j() -> FakeDriver:
    return FakeDriver()


@pytest.fixture
def mock_chroma_collection() -> FakeChromaCollection:
    return FakeChromaCollection()


@pytest.fixture
def mock_chromadb(mock_chroma_collection: FakeChromaCollection) -> FakeChromaClient:
    return FakeChromaClient(mock_chroma_collection)


@pytest.fixture
def fake_embeddings() -> FakeEmbeddings:
    return FakeEmbeddings()


@pytest.fixture
def mock_redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture(autouse=True)
def _no_real_langfuse(monkeypatch: pytest.MonkeyPatch) -> None:
    """app.dependencies._langfuse_client() constructs a REAL Langfuse SDK
    client — background ingestion/media-upload/prompt-cache threads and all
    — the moment anything calls get_langfuse()/get_langfuse_safe(), even
    with the fake test creds conftest sets above. Those threads don't just
    waste cycles: under starlette.testclient.TestClient (which drives the
    ASGI app from its own background thread/loop, see test_websocket.py),
    the concurrent threads produced a genuine "Windows fatal exception:
    access violation" crash during teardown. Autouse so no test can hit the
    real client by omission."""
    from unittest.mock import MagicMock

    monkeypatch.setattr("app.dependencies._langfuse_client", lambda: MagicMock(name="FakeLangfuseClient"))


# ----------------------------------------------------------------------
# Firm / user / auth
# ----------------------------------------------------------------------


@pytest_asyncio.fixture
async def fake_firm(db_session: AsyncSession) -> Firm:
    firm = Firm(name="Test Immigration Law", subscription_tier=SubscriptionTier.SOLO)
    db_session.add(firm)
    await db_session.commit()
    await db_session.refresh(firm)
    return firm


@pytest_asyncio.fixture
async def fake_user(db_session: AsyncSession, fake_firm: Firm) -> User:
    from app.api.auth import _hash_password

    user = User(
        email="attorney@testfirm.io",
        hashed_password=_hash_password("test-password-123"),
        name="Test Attorney",
        role=UserRole.ATTORNEY,
        firm_id=fake_firm.id,
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
def fake_jwt(fake_user: User, settings: Settings) -> str:
    from app.api.auth import _create_access_token

    return _create_access_token(fake_user, settings)


# ----------------------------------------------------------------------
# The ASGI app, with fakes wired onto app.state instead of the real
# lifespan's Neo4j/ChromaDB/Redis connections
# ----------------------------------------------------------------------


@pytest_asyncio.fixture
async def api_client(
    mock_neo4j: FakeDriver,
    mock_chromadb: FakeChromaClient,
    mock_redis: FakeRedis,
    db_session: AsyncSession,
) -> AsyncGenerator[httpx.AsyncClient, None]:
    import app.main as main_mod
    from app.models.database import get_db

    app = main_mod.app
    app.state.neo4j_driver = mock_neo4j
    app.state.chroma_client = mock_chromadb
    app.state.redis_client = mock_redis

    # The app's own get_db() dependency pulls from a module-level engine
    # created at import time, bound to whatever event loop existed then —
    # not necessarily this test's. Override it to reuse *this test's*
    # db_session (same engine, same loop) instead of fighting that.
    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test/api/v1") as client:
        yield client

    app.dependency_overrides.pop(get_db, None)
