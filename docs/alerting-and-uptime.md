# Alerting rules & uptime monitoring

Setup guide, not live config — the pieces below need either a deployed
Prometheus/Alertmanager (no cloud deployment exists yet, see
`docker-compose.prod.yml`) or a third-party SaaS account (UptimeRobot,
statuspage.io) this session has no credentials for. What's actually wired
and running today: `GET /metrics` (`app/observability/prometheus_metrics.py`)
and the CI Slack notification below.

## Query latency / error rate → PagerDuty

`monitoring/alerting-rules.yml` — real PromQL against the metrics this
section added. Point a deployed Prometheus + Alertmanager at it; wire
Alertmanager's `pagerduty_configs` receiver with your PagerDuty integration
key (deployment secret, not something to check into this repo).

## Any firm exceeds 90% monthly quota → email the firm admin

**Not a Prometheus rule** — deliberately. `app/observability/prometheus_metrics.py`'s
module docstring explains why per-firm data isn't exposed as a Prometheus
label: `{firm_id=...}` on an ever-growing, unbounded set of firms is a
cardinality blowup that never stops growing. Per-firm quota data already
has a home — `app/observability/metrics.py` (Postgres source of truth +
Redis accumulator) and `RateLimitMiddleware`, which already attaches an
`X-RateLimit-Warning` header once a firm crosses `RATE_LIMIT_SOFT_WARNING_THRESHOLD`
(default 80%) of its monthly quota.

The real gap: **no email delivery exists in this codebase at all.**
`app/api/auth.py`'s module docstring already flags this — signup/password-reset
"emails" are logged, not sent, because no SMTP/SES config exists in `Settings`.
Wiring real email (an SMTP or SES/SendGrid client, a `Settings.SMTP_*` block,
and a scheduled check — e.g. a Celery beat task querying
`get_firm_monthly_cost` / `Firm.queries_this_month` against each firm's limit
once a day) is the actual follow-up here, not something to fake with a
Prometheus rule that can't see per-firm data by design.

## LLM API key invalid/expired → immediate alert

`GET /health`'s `deepseek_api_key`/`google_api_key` checks are presence-only
(is a key configured at all), not a live call — see `app/main.py`'s
`health_check`, and its inline comment for why: a load balancer can probe
`/health` every few seconds, and a real validity check means a real API call
to the provider on every single probe, which is both slow and a good way to
get your own health checks rate-limited by DeepSeek/Google.

`monitoring/alerting-rules.yml`'s `ResearchQueryErrorRateHigh` is the
practical proxy today — an invalid/expired key shows up as a sudden failure-rate
spike. It can't distinguish "bad key" from "provider outage" from other
causes on its own; that differentiation happens by reading the JSON logs
(filter on `level=ERROR`, `name="vakeel.agents.llm_client"`) once paged.
A real "is the key itself valid" check would be a small scheduled job (cron
or Celery beat, every 15-30 min, not per-request) making one cheap real call
per provider — not built here to avoid scope-creeping a new scheduled-task
subsystem into a monitoring pass.

## Neo4j disk > 80% → warning

Needs a container/host-level metrics exporter — disk usage isn't something
an application-level `/metrics` endpoint can see. Add
[cAdvisor](https://github.com/google/cadvisor) as a service in
`docker-compose.prod.yml` (scrapes every container's resource usage,
including filesystem) and point Prometheus at it; the commented-out rule
shape would be:

```yaml
- alert: Neo4jDiskHigh
  expr: |
    (container_fs_usage_bytes{name="vakeel-ai-neo4j-1"} / container_fs_limit_bytes{name="vakeel-ai-neo4j-1"}) > 0.8
  for: 10m
  labels: {severity: warning}
```

Not added to `monitoring/alerting-rules.yml` directly since cAdvisor isn't
deployed anywhere yet — the rule would just never fire.

## Failed eval regression in CI → Slack notification

This one's real and wired — see `.github/workflows/ci.yml`'s
`eval-regression` job: a Slack notification step fires when the golden-set
script itself errors out (not on low scores — see Section 1's decision to
keep this job report-only, since the golden set isn't attorney-reviewed
ground truth yet). Requires the `SLACK_WEBHOOK_URL` secret (same one
`deploy.yml` uses) to be configured on the repo; until then this step
no-ops the same way `deploy.yml` does without its secrets.

## Uptime monitoring

1. **UptimeRobot** (free tier — https://uptimerobot.com): New Monitor ->
   HTTP(s) -> `https://<your-domain>/health` -> 5 min interval -> add an
   alert contact (email/Slack/PagerDuty, UptimeRobot supports all three on
   the free tier). Optionally add keyword monitoring for `"status":"ok"` in
   the response body so a `degraded` response (200, but a dependency check
   failing) counts as down, not just a non-2xx.
2. **Status page** (statuspage.io free tier, or an OSS alternative like
   [Upptime](https://github.com/upptime/upptime) if you'd rather not pay
   once you outgrow the free tier): create a page, add a component backed
   by the UptimeRobot monitor above (statuspage.io has a direct UptimeRobot
   integration), point `status.<your-domain>` at it via CNAME.

Both need a real domain and a deployed instance to monitor — neither exists
yet in this session (see Section 1's note on the same gap for GitHub
push/CI).
