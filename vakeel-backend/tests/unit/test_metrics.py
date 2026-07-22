"""Unit tests for app/observability/metrics.py — cost calculation is pure,
the DB aggregates use real Postgres (db_session), the Redis accumulator
uses FakeRedis."""

import pytest

from app.models.database import Firm, QueryStatus, ResearchQuery, User
from app.observability.metrics import (
    calculate_query_cost,
    get_firm_monthly_cost,
    get_firm_monthly_cost_cached,
    get_visa_category_costs,
    record_query_cost,
)

pytestmark = pytest.mark.unit


def test_calculate_query_cost_known_model() -> None:
    cost = calculate_query_cost("deepseek-chat", input_tokens=1000, output_tokens=1000)
    assert cost == pytest.approx(0.00014 + 0.00028)


def test_calculate_query_cost_unknown_model_returns_zero() -> None:
    assert calculate_query_cost("not-a-real-model", input_tokens=1000, output_tokens=1000) == 0.0


def test_calculate_query_cost_scales_with_tokens() -> None:
    small = calculate_query_cost("gemini-2.0-flash", input_tokens=500, output_tokens=0)
    large = calculate_query_cost("gemini-2.0-flash", input_tokens=1000, output_tokens=0)
    assert large == pytest.approx(small * 2)


async def _make_query(db_session, firm: Firm, user: User, *, cost_usd: float, visa_category: str) -> None:
    db_session.add(
        ResearchQuery(
            firm_id=firm.id,
            user_id=user.id,
            query_text="test",
            visa_category=visa_category,
            status=QueryStatus.COMPLETED,
            cost_usd=cost_usd,
        )
    )
    await db_session.commit()


async def test_get_firm_monthly_cost_sums_this_months_queries(db_session, fake_firm: Firm, fake_user: User) -> None:
    await _make_query(db_session, fake_firm, fake_user, cost_usd=0.10, visa_category="H-1B")
    await _make_query(db_session, fake_firm, fake_user, cost_usd=0.25, visa_category="asylum")

    total = await get_firm_monthly_cost(str(fake_firm.id), db_session)
    assert total == pytest.approx(0.35)


async def test_get_firm_monthly_cost_zero_for_firm_with_no_queries(db_session, fake_firm: Firm) -> None:
    total = await get_firm_monthly_cost(str(fake_firm.id), db_session)
    assert total == 0.0


async def test_get_visa_category_costs_grouped_by_category(db_session, fake_firm: Firm, fake_user: User) -> None:
    await _make_query(db_session, fake_firm, fake_user, cost_usd=0.10, visa_category="H-1B")
    await _make_query(db_session, fake_firm, fake_user, cost_usd=0.05, visa_category="H-1B")
    await _make_query(db_session, fake_firm, fake_user, cost_usd=0.20, visa_category="asylum")

    costs = await get_visa_category_costs(db_session, firm_id=str(fake_firm.id))

    assert costs["H-1B"] == pytest.approx(0.15)
    assert costs["asylum"] == pytest.approx(0.20)


async def test_record_and_get_firm_monthly_cost_cached_round_trip(mock_redis) -> None:
    await record_query_cost(mock_redis, "firm-xyz", 0.10, model_tier="deepseek-chat")
    await record_query_cost(mock_redis, "firm-xyz", 0.05, model_tier="deepseek-chat")

    cached = await get_firm_monthly_cost_cached(mock_redis, "firm-xyz")
    assert cached == pytest.approx(0.15)


async def test_get_firm_monthly_cost_cached_miss_returns_none(mock_redis) -> None:
    cached = await get_firm_monthly_cost_cached(mock_redis, "firm-never-queried")
    assert cached is None


async def test_record_query_cost_never_raises_on_redis_failure() -> None:
    class _ExplodingRedis:
        async def incrbyfloat(self, *args, **kwargs):
            raise ConnectionError("redis is down")

    await record_query_cost(_ExplodingRedis(), "firm-xyz", 0.10)  # must not raise
