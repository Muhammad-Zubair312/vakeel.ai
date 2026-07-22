"""Integration test: monthly quota enforcement (app/dependencies.py's
check_query_limit, DB-backed) and burst-limit enforcement
(RateLimitMiddleware, Redis-sorted-set-backed) on POST /research. The agent
is mocked — this is about the two independent rate-limiting layers
described in app/middleware/rate_limit.py's module docstring, not the agent
itself."""

from typing import Any, Dict
from unittest.mock import AsyncMock

import pytest

from app.agents.state import new_agent_state
from app.config import get_settings
from app.models.database import Firm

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


async def test_monthly_limit_exceeded_returns_429(
    api_client, fake_jwt: str, fake_firm: Firm, db_session, mocked_agent
) -> None:
    settings = get_settings()
    fake_firm.queries_this_month = settings.QUERIES_PER_MONTH_SOLO
    db_session.add(fake_firm)
    await db_session.commit()

    response = await api_client.post(
        "/research/",
        json={"query": "a query that is over the monthly quota"},
        headers={"Authorization": f"Bearer {fake_jwt}"},
    )

    assert response.status_code == 429
    assert "Monthly query limit" in response.json()["error"]["message"]
    mocked_agent.assert_not_called()  # rejected before the agent ever ran


async def test_burst_limit_allows_up_to_configured_rate_then_429s(
    api_client, fake_jwt: str, mocked_agent
) -> None:
    settings = get_settings()
    headers = {"Authorization": f"Bearer {fake_jwt}"}

    for i in range(settings.RATE_LIMIT_PER_MINUTE):
        response = await api_client.post(
            "/research/", json={"query": f"burst test query number {i}"}, headers=headers
        )
        assert response.status_code == 201, f"request {i} unexpectedly rate-limited"

    over_limit_response = await api_client.post(
        "/research/", json={"query": "burst test query over the limit"}, headers=headers
    )

    assert over_limit_response.status_code == 429
    assert "Retry-After" in over_limit_response.headers
    assert mocked_agent.call_count == settings.RATE_LIMIT_PER_MINUTE


async def test_soft_warning_header_appears_near_monthly_limit(
    api_client, fake_jwt: str, fake_firm: Firm, db_session, mocked_agent
) -> None:
    settings = get_settings()
    fake_firm.queries_this_month = int(settings.QUERIES_PER_MONTH_SOLO * settings.RATE_LIMIT_SOFT_WARNING_THRESHOLD) + 1
    db_session.add(fake_firm)
    await db_session.commit()

    response = await api_client.post(
        "/research/", json={"query": "a query near the monthly soft-warning threshold"}, headers={"Authorization": f"Bearer {fake_jwt}"}
    )

    assert response.status_code == 201
    assert "X-RateLimit-Warning" in response.headers
