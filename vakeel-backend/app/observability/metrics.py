"""Cost attribution across the LLM providers actually used in this codebase
— Gemini Flash (Section 2 ingestion: entity/relationship extraction, plus
the query/document embeddings shared by Sections 2-4) and DeepSeek (Section
3 agent reasoning). Claude Sonnet pricing is kept for forward compatibility
with the "Complex multi-hop -> Claude Sonnet" tier mentioned in the original
project brief, even though Section 3 ultimately routed that tier to
DeepSeek Reasoner instead.

Prices below are a point-in-time snapshot and WILL drift — this is the
single place to update them. Every cost estimate elsewhere in the codebase
(app/api/research_common.py, app/ingestion/pipeline.py, app/evals/runner.py)
currently keeps its own inline blended-rate placeholder rather than
sourcing from here, because none of them track input/output tokens broken
down per model call yet (AgentState only has a combined token_count) — see
each of those files' module docstrings. Wiring them to calculate_query_cost
is the natural follow-up once that per-call breakdown exists.

Tracks cost at four granularities:
- Per query -> ResearchQuery.cost_usd (already written by research_common.py)
- Per firm per month -> Redis accumulator (record_query_cost /
  get_firm_monthly_cost_cached) for fast dashboards, backed by the DB
  aggregate (get_firm_monthly_cost) as the source of truth
- Per visa_category -> get_visa_category_costs, for product analytics
- Per model tier -> the Redis accumulator's per-tier sub-key
"""

import datetime
import logging
from typing import Any, Dict, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import ResearchQuery

logger = logging.getLogger("vakeel.observability.metrics")

COST_PER_1K_TOKENS: Dict[str, Dict[str, float]] = {
    "gemini-2.0-flash": {"input": 0.000075, "output": 0.0003},
    "gemini-1.5-flash": {"input": 0.000075, "output": 0.0003},
    "gemini-1.5-pro": {"input": 0.00125, "output": 0.005},
    "claude-sonnet": {"input": 0.003, "output": 0.015},
    "deepseek-v4-flash": {"input": 0.00014, "output": 0.00028},
    "deepseek-v4-pro": {"input": 0.00055, "output": 0.00219},
}

_MONTHLY_COST_KEY_PREFIX = "cost:firm_month"
_MONTHLY_COST_KEY_TTL_SECONDS = 60 * 60 * 24 * 40  # ~40 days, comfortably past month-end


def calculate_query_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    rates = COST_PER_1K_TOKENS.get(model)
    if rates is None:
        logger.warning("metrics.unknown_model_pricing", extra={"model": model})
        return 0.0
    return (input_tokens / 1000) * rates["input"] + (output_tokens / 1000) * rates["output"]


async def get_firm_monthly_cost(
    firm_id: str, db: AsyncSession, year: Optional[int] = None, month: Optional[int] = None
) -> float:
    """Sum ResearchQuery.cost_usd for a firm within a calendar month
    (defaults to the current month). Source of truth — always accurate,
    but a full DB aggregate; prefer get_firm_monthly_cost_cached for a
    dashboard's hot path and fall back to this on a cache miss."""
    now = datetime.datetime.now(datetime.timezone.utc)
    year = year or now.year
    month = month or now.month
    start = datetime.datetime(year, month, 1, tzinfo=datetime.timezone.utc)
    end = (
        datetime.datetime(year + 1, 1, 1, tzinfo=datetime.timezone.utc)
        if month == 12
        else datetime.datetime(year, month + 1, 1, tzinfo=datetime.timezone.utc)
    )

    result = await db.execute(
        select(func.coalesce(func.sum(ResearchQuery.cost_usd), 0.0)).where(
            ResearchQuery.firm_id == firm_id,
            ResearchQuery.created_at >= start,
            ResearchQuery.created_at < end,
        )
    )
    return float(result.scalar_one())


async def get_visa_category_costs(db: AsyncSession, firm_id: Optional[str] = None) -> Dict[str, float]:
    """Sum cost_usd grouped by visa_category — for product analytics on
    which practice areas drive spend. Firm-scoped if firm_id is given,
    otherwise platform-wide."""
    stmt = select(ResearchQuery.visa_category, func.coalesce(func.sum(ResearchQuery.cost_usd), 0.0)).group_by(
        ResearchQuery.visa_category
    )
    if firm_id is not None:
        stmt = stmt.where(ResearchQuery.firm_id == firm_id)

    result = await db.execute(stmt)
    return {(category or "unspecified"): float(total) for category, total in result.all()}


def _monthly_cost_key(firm_id: str, year: int, month: int) -> str:
    return f"{_MONTHLY_COST_KEY_PREFIX}:{firm_id}:{year:04d}-{month:02d}"


async def record_query_cost(
    redis_client: Any, firm_id: str, cost_usd: float, model_tier: Optional[str] = None
) -> None:
    """Increment the Redis accumulator for this firm's current-month spend
    (fast path for dashboards). The DB (ResearchQuery.cost_usd) remains the
    source of truth — this is a cache, not a replacement, and a failure
    here must never break the request that triggered it."""
    now = datetime.datetime.now(datetime.timezone.utc)
    key = _monthly_cost_key(firm_id, now.year, now.month)
    try:
        await redis_client.incrbyfloat(key, cost_usd)
        await redis_client.expire(key, _MONTHLY_COST_KEY_TTL_SECONDS)
        if model_tier:
            tier_key = f"{key}:tier:{model_tier}"
            await redis_client.incrbyfloat(tier_key, cost_usd)
            await redis_client.expire(tier_key, _MONTHLY_COST_KEY_TTL_SECONDS)
    except Exception as exc:  # noqa: BLE001
        logger.warning("metrics.record_query_cost_failed", extra={"firm_id": firm_id, "error": str(exc)})


async def get_firm_monthly_cost_cached(redis_client: Any, firm_id: str) -> Optional[float]:
    """Fast path for get_firm_monthly_cost — returns None on a cache miss
    so the caller can fall back to the DB aggregate."""
    now = datetime.datetime.now(datetime.timezone.utc)
    key = _monthly_cost_key(firm_id, now.year, now.month)
    try:
        raw = await redis_client.get(key)
    except Exception as exc:  # noqa: BLE001
        logger.warning("metrics.get_cached_cost_failed", extra={"firm_id": firm_id, "error": str(exc)})
        return None
    return float(raw) if raw is not None else None
