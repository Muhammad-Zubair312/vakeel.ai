"""Integration test: firm A cannot access firm B's research queries,
context graphs, or cached results through the HTTP API. The agent is
mocked — this is about the tenant-scoping logic in app/api/research.py and
app/llm/cache.py, not the agent itself."""

from typing import Any, Dict
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.state import new_agent_state
from app.models.database import Firm, SubscriptionTier, User, UserRole

pytestmark = pytest.mark.integration


def _canned_state(**overrides: Any) -> Dict[str, Any]:
    state = dict(new_agent_state(
        query="test query", firm_id="f", user_id="u", session_id="s", langfuse_trace_id="t"
    ))
    state.update({
        "query_type": "h1b",
        "final_answer": "Yes, an amended petition is required.\n\n---\n*UPL disclaimer*",
        "citations": [{"case_name": "Matter of Simeio Solutions, LLC", "citation_string": "26 I&N Dec. 542", "court": "BIA", "url": None}],
        "confidence": 0.9,
        "token_count": 500,
    })
    state.update(overrides)
    return state


@pytest.fixture
def mocked_agent(monkeypatch: pytest.MonkeyPatch):
    import app.api.research as research_mod

    mock = AsyncMock(return_value=_canned_state())
    monkeypatch.setattr(research_mod, "run_research_agent", mock)
    return mock


@pytest_asyncio.fixture
async def firm_b(db_session: AsyncSession) -> Firm:
    firm = Firm(name="Rival Immigration Law", subscription_tier=SubscriptionTier.SOLO)
    db_session.add(firm)
    await db_session.commit()
    await db_session.refresh(firm)
    return firm


@pytest_asyncio.fixture
async def user_b(db_session: AsyncSession, firm_b: Firm) -> User:
    from app.api.auth import _hash_password

    user = User(
        email="attorney@rivalfirm.io",
        hashed_password=_hash_password("other-password-456"),
        name="Rival Attorney",
        role=UserRole.ATTORNEY,
        firm_id=firm_b.id,
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
def jwt_b(user_b: User, settings) -> str:
    from app.api.auth import _create_access_token

    return _create_access_token(user_b, settings)


async def test_firm_b_cannot_get_firm_a_research_query(
    api_client, fake_jwt: str, jwt_b: str, mocked_agent
) -> None:
    create_response = await api_client.post(
        "/research/",
        json={"query": "Does an H-1B worksite change require an amended petition?"},
        headers={"Authorization": f"Bearer {fake_jwt}"},
    )
    query_id = create_response.json()["id"]

    cross_firm_response = await api_client.get(
        f"/research/{query_id}", headers={"Authorization": f"Bearer {jwt_b}"}
    )

    assert cross_firm_response.status_code == 404

    same_firm_response = await api_client.get(
        f"/research/{query_id}", headers={"Authorization": f"Bearer {fake_jwt}"}
    )
    assert same_firm_response.status_code == 200


async def test_firm_b_cannot_get_firm_a_context_graph(
    api_client, fake_jwt: str, jwt_b: str, mocked_agent
) -> None:
    create_response = await api_client.post(
        "/research/",
        json={"query": "Does an H-1B worksite change require an amended petition?"},
        headers={"Authorization": f"Bearer {fake_jwt}"},
    )
    query_id = create_response.json()["id"]

    cross_firm_response = await api_client.get(
        f"/research/{query_id}/graph", headers={"Authorization": f"Bearer {jwt_b}"}
    )

    assert cross_firm_response.status_code == 404


async def test_identical_query_across_firms_does_not_share_cache(
    api_client, fake_jwt: str, jwt_b: str, mocked_agent
) -> None:
    payload = {"query": "Does an H-1B worksite change require an amended petition?", "visa_category": "H-1B"}

    firm_a_response = await api_client.post(
        "/research/", json=payload, headers={"Authorization": f"Bearer {fake_jwt}"}
    )
    firm_b_response = await api_client.post(
        "/research/", json=payload, headers={"Authorization": f"Bearer {jwt_b}"}
    )

    assert firm_a_response.json()["id"] != firm_b_response.json()["id"]
    assert mocked_agent.call_count == 2  # firm B's identical query is a cache MISS, not a hit off firm A's entry
