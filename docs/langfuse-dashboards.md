# Langfuse dashboards

Langfuse tracing is already wired into the code
(`app/observability/langfuse.py`'s `VakeelObservability`, plus
`app/agents/tracing.py`'s lighter inline `log_span()` used directly by the
Planner/Retriever/Validator nodes — see that module's docstring for why both
exist). This doc is a setup guide for the dashboard *views*, not code —
those live in your Langfuse project's UI/API, which needs a real account and
`LANGFUSE_SECRET_KEY`/`LANGFUSE_PUBLIC_KEY` this environment only has
placeholders for (see `vakeel-backend/.env.example`).

One correction from the original spec before you build these: **"Model
routing distribution (Flash vs Pro vs Sonnet %)" doesn't match what's
actually deployed.** Agent reasoning (Planner/Retriever/Validator) routes
entirely through DeepSeek — `deepseek-chat` vs `deepseek-reasoner`, see
`app/agents/llm_client.py` and `AgentState.model_tier`. Gemini is used only
for ingestion extraction and embeddings (never in the live query path), and
Claude Sonnet pricing was kept in `app/observability/metrics.py` for
forward-compatibility but was never wired into the runtime agent — see that
file's module docstring. Build "model routing distribution" against
`model_tier` (`deepseek-chat` / `deepseek-reasoner`), not Flash/Pro/Sonnet.

## Recommended views

Each maps to Langfuse's trace/observation filtering & metrics API
(Dashboards -> New Dashboard, or the `/api/public/metrics` endpoint for a
custom BI pull):

| View | Langfuse query |
|---|---|
| Daily active users per firm | Group traces by `metadata.firm_id`, count distinct `userId`, bucket by day |
| Avg latency per query type | Group observations by `metadata.query_type` (set on the root trace — see `trace_research_query`'s `metadata` arg), average `latency` |
| Model routing distribution | Group generations by `model` (`deepseek-chat` / `deepseek-reasoner`), count % |
| Cost per firm per day | Sum `calculatedTotalCost` on generations, grouped by `metadata.firm_id`, bucketed by day — note: `app/observability/metrics.py`'s Postgres/Redis cost tracking is the source of truth for billing; this Langfuse view is for engineering visibility, not invoicing |
| Retrieval quality trend (weekly) | Filter traces with a `citation_recall` or `judge_score` score (written by `app/evals/runner.py` via `score_response()`), average per week |
| Error rate by endpoint | Traces with a non-null `level=ERROR` observation, grouped by the root trace's `name` (`research_query`, etc.), as % of total traces in that group |

## Setup

1. Create a Langfuse Cloud project (or self-host) — https://cloud.langfuse.com
2. Set real `LANGFUSE_SECRET_KEY` / `LANGFUSE_PUBLIC_KEY` in production's
   `.env.production` (see `docker-compose.prod.yml`).
3. Build the views above under Dashboards. Langfuse also supports exporting
   trace data to a warehouse (BigQuery/S3 export) if you want these in an
   existing BI tool instead.
