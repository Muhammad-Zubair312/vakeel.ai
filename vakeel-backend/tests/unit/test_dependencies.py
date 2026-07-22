"""Unit tests for app/dependencies.py — calls the dependency functions
directly (not through FastAPI's DI) so each branch can be exercised in
isolation. get_current_user/get_current_firm/check_query_limit already get
end-to-end coverage via the integration suite; this file targets the
specific error branches that only a malformed/edge-case input reaches."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from jose import jwt

from app.dependencies import (
    check_query_limit,
    get_chroma_client,
    get_current_firm,
    get_current_user,
    get_langfuse,
    get_langfuse_safe,
    get_neo4j_driver,
    get_neo4j_session,
    get_redis_client,
)
from app.models.database import Firm, SubscriptionTier, User, UserRole

pytestmark = pytest.mark.unit


async def test_get_current_user_raises_for_garbage_token(db_session, settings) -> None:
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(token="not-a-real-jwt", db=db_session, settings=settings)
    assert exc_info.value.status_code == 401


async def test_get_current_user_raises_when_token_is_none(db_session, settings) -> None:
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(token=None, db=db_session, settings=settings)
    assert exc_info.value.status_code == 401


async def test_get_current_user_raises_when_sub_is_not_a_uuid(db_session, settings) -> None:
    bad_token = jwt.encode({"sub": "not-a-uuid"}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(token=bad_token, db=db_session, settings=settings)
    assert exc_info.value.status_code == 401


async def test_get_current_user_raises_when_user_does_not_exist(db_session, settings) -> None:
    import uuid

    token = jwt.encode({"sub": str(uuid.uuid4())}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(token=token, db=db_session, settings=settings)
    assert exc_info.value.status_code == 401


async def test_get_current_user_raises_when_user_inactive(db_session, fake_firm: Firm, settings) -> None:
    from app.api.auth import _hash_password

    user = User(
        email="inactive@testfirm.io", hashed_password=_hash_password("x"), name="Inactive",
        role=UserRole.ATTORNEY, firm_id=fake_firm.id, is_active=False,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    token = jwt.encode({"sub": str(user.id)}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(token=token, db=db_session, settings=settings)
    assert exc_info.value.status_code == 401


async def test_get_current_user_returns_user_on_success(db_session, fake_user: User, settings) -> None:
    token = jwt.encode({"sub": str(fake_user.id)}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    user = await get_current_user(token=token, db=db_session, settings=settings)
    assert user.id == fake_user.id


async def test_get_current_firm_raises_404_when_firm_missing(db_session) -> None:
    import uuid

    phantom_user = User(
        id=uuid.uuid4(), email="ghost@nowhere.io", hashed_password="x", name="Ghost",
        role=UserRole.ATTORNEY, firm_id=uuid.uuid4(), is_active=True,
    )
    with pytest.raises(HTTPException) as exc_info:
        await get_current_firm(user=phantom_user, db=db_session)
    assert exc_info.value.status_code == 404


async def test_get_current_firm_returns_firm_on_success(db_session, fake_user: User, fake_firm: Firm) -> None:
    firm = await get_current_firm(user=fake_user, db=db_session)
    assert firm.id == fake_firm.id


async def test_check_query_limit_raises_429_when_at_limit(settings) -> None:
    firm = Firm(name="At Limit Firm", subscription_tier=SubscriptionTier.SOLO, queries_this_month=settings.QUERIES_PER_MONTH_SOLO)
    with pytest.raises(HTTPException) as exc_info:
        await check_query_limit(firm=firm, settings=settings)
    assert exc_info.value.status_code == 429


async def test_check_query_limit_allows_when_under_limit(settings) -> None:
    firm = Firm(name="Under Limit Firm", subscription_tier=SubscriptionTier.SOLO, queries_this_month=0)
    result = await check_query_limit(firm=firm, settings=settings)
    assert result is firm


async def test_get_neo4j_session_yields_and_closes(mock_neo4j) -> None:
    fake_request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(neo4j_driver=mock_neo4j)))

    agen = get_neo4j_session(fake_request)
    session = await agen.__anext__()
    assert session is not None

    with pytest.raises(StopAsyncIteration):
        await agen.__anext__()


def test_get_neo4j_driver_returns_state_driver(mock_neo4j) -> None:
    fake_request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(neo4j_driver=mock_neo4j)))
    assert get_neo4j_driver(fake_request) is mock_neo4j


def test_get_chroma_client_returns_state_client(mock_chromadb) -> None:
    fake_request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(chroma_client=mock_chromadb)))
    assert get_chroma_client(fake_request) is mock_chromadb


def test_get_redis_client_returns_state_client(mock_redis) -> None:
    fake_request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(redis_client=mock_redis)))
    assert get_redis_client(fake_request) is mock_redis


def test_get_langfuse_returns_client() -> None:
    # app.dependencies._langfuse_client is patched to a fake by the autouse
    # _no_real_langfuse fixture (see conftest.py) — this just confirms
    # get_langfuse() forwards whatever that returns.
    assert get_langfuse() is not None


def test_get_langfuse_safe_returns_none_on_construction_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom():
        raise RuntimeError("langfuse unreachable")

    monkeypatch.setattr("app.dependencies._langfuse_client", _boom)
    assert get_langfuse_safe() is None
