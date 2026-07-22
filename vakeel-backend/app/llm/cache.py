"""Research result cache, backed by Redis.

Named `ResearchCache` rather than "semantic cache" deliberately: this
implementation matches on a *normalized exact* query (case/whitespace
folded, firm + visa category scoped), not embedding similarity — it catches
"the same question asked twice" cheaply, but not paraphrases. A true
embedding-similarity cache (nearest-neighbor lookup against past query
vectors, e.g. via a small Chroma collection) is a reasonable future
upgrade; this intentionally doesn't claim that capability until it's built.

Section 3 (performance) cache-tier status, for anyone tracing that spec
against the actual code: this class is what it called the L1 cache (exact-
match, not semantic — see above). "L2 prompt cache" needs no code here —
the agents call DeepSeek exclusively (app/agents/llm_client.py), which
caches repeated prompt prefixes automatically server-side; the only
requirement is a stable system-prompt prefix, which validator.py/planner.py
already have (module-level constants, not rebuilt per request). "L3 entity
cache" (BIA decision metadata, TTL 24h) and "L4 policy freshness cache"
(USCIS memo currency, TTL 1h) are not built — both are new subsystems, not
an optimization of something existing, and were left out of that pass
rather than built speculatively.
"""

import hashlib
import json
import logging
from typing import Any, Optional

from app.config import Settings, get_settings
from app.observability.prometheus_metrics import record_cache_hit, record_cache_miss

logger = logging.getLogger("vakeel.llm.cache")

_KEY_PREFIX = "research_cache"


def _cache_key(firm_id: str, query: str, visa_category: Optional[str]) -> str:
    normalized = " ".join(query.strip().lower().split())
    digest = hashlib.sha256(f"{firm_id}|{normalized}|{visa_category or ''}".encode("utf-8")).hexdigest()
    return f"{_KEY_PREFIX}:{digest}"


class ResearchCache:
    """Thin Redis wrapper — `get`/`set` take a Pydantic-model-shaped payload
    (anything JSON-serializable via `.model_dump(mode="json")` or a plain
    dict) and hand back a plain dict on hit, so callers stay agnostic to
    which response model is in use."""

    def __init__(self, redis_client: Any, settings: Optional[Settings] = None):
        self._redis = redis_client
        self._settings = settings or get_settings()

    async def get(self, *, firm_id: str, query: str, visa_category: Optional[str]) -> Optional[dict]:
        if self._redis is None:
            return None
        try:
            raw = await self._redis.get(_cache_key(firm_id, query, visa_category))
        except Exception as exc:  # noqa: BLE001 — cache failures must never break the request
            logger.warning("research_cache.get_failed", extra={"error": str(exc)})
            return None

        if raw is None:
            record_cache_miss()
            return None
        try:
            result = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            record_cache_miss()
            return None
        record_cache_hit()
        return result

    async def set(self, *, firm_id: str, query: str, visa_category: Optional[str], payload: Any) -> None:
        if self._redis is None:
            return

        if hasattr(payload, "model_dump"):
            data = payload.model_dump(mode="json")
        else:
            data = payload

        try:
            await self._redis.set(
                _cache_key(firm_id, query, visa_category),
                json.dumps(data),
                ex=self._settings.RESEARCH_CACHE_TTL_SECONDS,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("research_cache.set_failed", extra={"error": str(exc)})
