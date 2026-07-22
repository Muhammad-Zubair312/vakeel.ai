"""Integration test for POST/GET /research with the agent MOCKED — this
file tests the HTTP/auth/DB/caching layer in app/api/research.py, not the
agent itself (see test_agent_h1b.py / test_agent_asylum.py for that)."""

from typing import Any, Dict
from unittest.mock import AsyncMock

import pytest
from prometheus_client import REGISTRY

from app.agents.state import new_agent_state

pytestmark = pytest.mark.integration


def _counter_total(name: str) -> float:
    """Sum every labeled sample of a Counter (name including the `_total`
    suffix, e.g. "vakeel_queries_total") across the whole process-wide
    registry — used to assert "a research success was recorded" without
    pinning down exact label values or fighting other tests' side effects
    on the same (module-global) registry. Matches on the sample name, not
    the metric family name — prometheus_client's collected family name has
    the `_total` suffix stripped (it's re-added only on the sample itself)."""
    return sum(s.value for metric in REGISTRY.collect() for s in metric.samples if s.name == name)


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


async def test_create_research_returns_201_with_answer(api_client, fake_jwt: str, mocked_agent) -> None:
    response = await api_client.post(
        "/research/",
        json={"query": "Does an H-1B worksite change require an amended petition?", "visa_category": "H-1B"},
        headers={"Authorization": f"Bearer {fake_jwt}"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "completed"
    assert body["confidence"] == 0.9
    assert len(body["citations"]) == 1
    assert "amended petition" in body["answer"]
    # UPL disclaimer must be on every response, not opt-in — see
    # app/models/response.py's ResearchResponse.disclaimer default.
    assert "not constitute legal advice" in body["disclaimer"]


async def test_create_research_success_records_prometheus_metric(api_client, fake_jwt: str, mocked_agent) -> None:
    before = _counter_total("vakeel_queries_total")

    response = await api_client.post(
        "/research/",
        json={"query": "Does an H-1B worksite change require an amended petition?", "visa_category": "H-1B"},
        headers={"Authorization": f"Bearer {fake_jwt}"},
    )

    assert response.status_code == 201
    assert _counter_total("vakeel_queries_total") == before + 1


async def test_create_research_requires_auth(api_client, mocked_agent) -> None:
    response = await api_client.post("/research/", json={"query": "test query about visas"})
    assert response.status_code == 401


async def test_get_research_returns_persisted_result(api_client, fake_jwt: str, mocked_agent) -> None:
    create_response = await api_client.post(
        "/research/", json={"query": "test query about H-1B portability"}, headers={"Authorization": f"Bearer {fake_jwt}"}
    )
    query_id = create_response.json()["id"]

    get_response = await api_client.get(f"/research/{query_id}", headers={"Authorization": f"Bearer {fake_jwt}"})

    assert get_response.status_code == 200
    assert get_response.json()["id"] == query_id


async def test_get_research_404_for_unknown_id(api_client, fake_jwt: str) -> None:
    response = await api_client.get(
        "/research/00000000-0000-0000-0000-000000000000", headers={"Authorization": f"Bearer {fake_jwt}"}
    )
    assert response.status_code == 404


async def test_get_research_404_for_malformed_id(api_client, fake_jwt: str) -> None:
    response = await api_client.get("/research/not-a-uuid", headers={"Authorization": f"Bearer {fake_jwt}"})
    assert response.status_code == 404


async def test_second_identical_query_hits_cache_and_skips_agent(api_client, fake_jwt: str, mocked_agent) -> None:
    payload = {"query": "Does an H-1B worksite change require an amended petition?", "visa_category": "H-1B"}
    headers = {"Authorization": f"Bearer {fake_jwt}"}

    first = await api_client.post("/research/", json=payload, headers=headers)
    second = await api_client.post("/research/", json=payload, headers=headers)

    assert first.json()["id"] == second.json()["id"]
    assert mocked_agent.call_count == 1  # the second call was served from cache, not the agent


async def test_guardrail_exceeded_returns_422(api_client, fake_jwt: str, monkeypatch: pytest.MonkeyPatch) -> None:
    import app.api.research as research_mod
    from app.agents.guardrails import LoopBudgetExceeded

    monkeypatch.setattr(research_mod, "run_research_agent", AsyncMock(side_effect=LoopBudgetExceeded("too many hops")))

    response = await api_client.post(
        "/research/", json={"query": "a query that loops forever hypothetically"}, headers={"Authorization": f"Bearer {fake_jwt}"}
    )

    assert response.status_code == 422


async def test_time_budget_exceeded_returns_504(api_client, fake_jwt: str, monkeypatch: pytest.MonkeyPatch) -> None:
    import app.api.research as research_mod
    from app.agents.guardrails import TimeBudgetExceeded

    monkeypatch.setattr(research_mod, "run_research_agent", AsyncMock(side_effect=TimeBudgetExceeded("timed out")))

    response = await api_client.post(
        "/research/", json={"query": "a query that times out hypothetically"}, headers={"Authorization": f"Bearer {fake_jwt}"}
    )

    assert response.status_code == 504


async def test_unexpected_agent_error_returns_500_without_leaking_details(
    api_client, fake_jwt: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.api.research as research_mod

    monkeypatch.setattr(
        research_mod, "run_research_agent", AsyncMock(side_effect=RuntimeError("some internal db connection string leaked here"))
    )

    response = await api_client.post(
        "/research/", json={"query": "a query that crashes hypothetically"}, headers={"Authorization": f"Bearer {fake_jwt}"}
    )

    assert response.status_code == 500
    assert "some internal db connection string" not in response.text
