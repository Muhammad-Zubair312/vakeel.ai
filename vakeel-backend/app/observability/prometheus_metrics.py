"""Prometheus metrics — GET /metrics (see app/main.py).

Deliberately does NOT label anything by firm_id, unlike the spec's literal
`vakeel_queries_total{firm_id, visa_category, model_tier}`: a label on an
unbounded, ever-growing dimension (one time series per firm, forever) is a
textbook Prometheus cardinality blowup — every new firm signup permanently
adds a new series that never gets cleaned up. Per-firm cost/usage already
has a home in app/observability/metrics.py (Postgres + a Redis accumulator,
queried per-firm on demand) — that's the right tool for unbounded-cardinality
per-tenant data; Prometheus is for bounded-cardinality aggregate/infra
metrics. visa_category (~6 known values) and model_tier (2 known values,
both DeepSeek — see note below) stay, since they're bounded.

model_tier note: the spec's "Flash vs Pro vs Sonnet %" framing predates how
this actually shipped — Section 3 routes agent reasoning entirely through
DeepSeek (deepseek-v4-flash / deepseek-v4-pro, see app/agents/llm_client.py);
Gemini is used only for ingestion extraction and embeddings, Claude Sonnet
was never wired into the runtime agent path (see
app/observability/metrics.py's module docstring). model_tier values below
reflect what's actually in AgentState, not the spec's placeholder tiers.
"""

from prometheus_client import Counter, Gauge, Histogram

QUERIES_TOTAL = Counter(
    "vakeel_queries_total",
    "Completed research queries",
    ["visa_category", "model_tier"],
)

QUERIES_FAILED_TOTAL = Counter(
    "vakeel_queries_failed_total",
    "Research queries that errored (guardrail trip, agent exception, timeout)",
)

QUERY_LATENCY_SECONDS = Histogram(
    "vakeel_query_latency_seconds",
    "End-to-end research query latency",
    ["query_type"],
    buckets=(0.5, 1, 2, 5, 10, 15, 20, 30, 45, 60),
)

AGENT_LOOP_COUNT = Histogram(
    "vakeel_agent_loop_count",
    "Planner/Retriever/Validator loop iterations per query",
    ["query_type"],
    buckets=(1, 2, 3, 4, 5, 6, 7, 8),
)

CIRCUIT_SPLIT_DETECTED_TOTAL = Counter(
    "vakeel_circuit_split_detected_total",
    "Queries where a circuit split was detected",
)

CACHE_HITS_TOTAL = Counter("vakeel_cache_hits_total", "Research cache hits")
CACHE_MISSES_TOTAL = Counter("vakeel_cache_misses_total", "Research cache misses")

# Set directly (hits/(hits+misses)) alongside the counters above, rather
# than derived in PromQL, so a dashboard can show it with no query logic —
# see record_cache_hit/record_cache_miss below.
CACHE_HIT_RATIO = Gauge("vakeel_cache_hit_ratio", "Research cache hit ratio (0-1)")

# Sessions here means "non-expired refresh tokens in Redis" — a session
# outlives any single access token (see Section 2's refresh-token rotation),
# so this is a closer proxy for "how many logged-in users" than counting
# access-token activity would be. Set at scrape time in the /metrics handler
# (app/main.py) via a Redis SCAN, not a background poller — see that
# handler for why (cheap enough at expected scale, avoids a second
# always-running task).
ACTIVE_SESSIONS = Gauge("vakeel_active_sessions", "Non-expired refresh tokens in Redis")


def record_query_success(visa_category: str, model_tier: str, query_type: str, loop_count: int, latency_ms: int) -> None:
    QUERIES_TOTAL.labels(visa_category=visa_category or "unspecified", model_tier=model_tier).inc()
    QUERY_LATENCY_SECONDS.labels(query_type=query_type).observe(latency_ms / 1000)
    AGENT_LOOP_COUNT.labels(query_type=query_type).observe(loop_count)


def record_query_failure() -> None:
    QUERIES_FAILED_TOTAL.inc()


def record_circuit_split_detected() -> None:
    CIRCUIT_SPLIT_DETECTED_TOTAL.inc()


# prometheus_client's Counter is deliberately write-only from the app's side
# (no public "read current value" API — reads are meant to happen via a
# scrape + PromQL) — mirrored here in plain ints instead of reaching into
# Counter's private _value attribute, just to compute this ratio.
_hits = 0
_misses = 0


def _update_cache_hit_ratio() -> None:
    total = _hits + _misses
    if total > 0:
        CACHE_HIT_RATIO.set(_hits / total)


def record_cache_hit() -> None:
    global _hits
    CACHE_HITS_TOTAL.inc()
    _hits += 1
    _update_cache_hit_ratio()


def record_cache_miss() -> None:
    global _misses
    CACHE_MISSES_TOTAL.inc()
    _misses += 1
    _update_cache_hit_ratio()
