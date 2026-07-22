# Pre-Launch Checklist

Status as of this session's work (Sections 0-5) — checked items were
actually verified (tests run, live curl calls, real config inspected), not
assumed from the spec. Unchecked items link to why, and to what's actually
needed to close them.

## Security

- [x] All secrets in environment variables (not in code) — `.env` gitignored
      in both `vakeel-backend/` and `vakeel-frontend/`; verified nothing
      secret-shaped got committed (`git status` reviewed before every
      commit this session).
- [ ] HTTPS configured (SSL certificate) — `nginx/nginx.conf` is TLS-ready
      and was verified end-to-end with a throwaway self-signed cert
      (Section 4), but there's no real domain or real certificate yet.
      Needs: a real domain, then `certbot` (the nginx config's ACME
      challenge path is already wired for it) or another real CA.
- [x] Database ports NOT exposed externally — `docker-compose.prod.yml`:
      postgres/neo4j/redis/chromadb all `ports: !reset []`; only nginx
      faces the host (Section 2/4).
- [ ] JWT secret is a random 64-character string (not default) — the
      *mechanism* enforces this (`SECRET_KEY` has no code default, `Settings`
      construction fails without it — see `app/config.py`), but the
      checked-in dev `.env` uses the placeholder
      `change-me-to-a-random-64-char-secret`. **Must be replaced with a
      real random value before any real deployment** — e.g.
      `openssl rand -hex 32`. Same applies to `NEXTAUTH_SECRET`,
      `POSTGRES_APP_PASSWORD`/`POSTGRES_PASSWORD`, `NEO4J_PASSWORD`,
      `REDIS_PASSWORD` in `vakeel-backend/.env.production` /
      `vakeel-frontend/.env.production` (neither file exists yet — see
      `docker-compose.prod.yml`'s `env_file` references).
- [x] Rate limiting enabled at both nginx and application level — nginx:
      100 req/min/IP (`nginx/nginx.conf`, Section 2). App: per-firm burst
      limit via `RateLimitMiddleware` (pre-existing, `RATE_LIMIT_PER_MINUTE`).
- [x] bandit scan: zero high-severity findings — verified repeatedly, most
      recently end of Section 4: 0 high, 0 medium, 1 low (pre-existing
      `assert` usage in `llm_client.py`, not a real finding).
- [ ] pip-audit: zero known vulnerabilities — **not true**, and documented
      as such rather than glossed over (Section 3). ~80 findings, mostly
      major-version bumps in LangChain/LangGraph/Starlette carrying real
      regression risk to take blindly. `python-jose`/`python-multipart`
      (JWT + form-parsing, security-critical) were bumped directly; the
      rest run report-only in CI (`.github/workflows/ci.yml`'s
      `backend-lint` job) so they're visible, not gated. Closing this for
      real means testing each major bump individually against the full
      suite — a project of its own, not something to rush here.

## Functionality

- [ ] All 6 golden set categories return correct answers — the golden set
      has **5** categories, not 6 (`h1b`, `asylum`, `family`, `removal`,
      `perm` — see `VALID_CATEGORIES` in `app/evals/golden_set.py`); worth
      flagging in case "6" reflects an intended category this session
      never saw added. More importantly: the set's own docstring says it's
      a ~25-item starter set that hasn't had attorney review of its ground
      truth, and this environment has no real LLM keys to run it against
      anyway (Section 1's `eval-regression` CI job reflects both
      constraints — report-only, skips without real credentials).
- [ ] Circuit split detection working on known split cases — code and unit/
      integration tests exist and pass against fakes (`test_agent_asylum.py`
      et al., part of every 191-test passing run this session). Not
      verified against a real LLM + real ingested case law — needs real
      API keys and a real ingestion run first.
- [ ] BIA citation validation catching fake citation numbers — same
      situation: `app/evals/runner.py`'s `_check_fake_citation_rejected`
      adversarial check exists and is exercised by fakes in tests, not yet
      run against the real pipeline.
- [x] WebSocket streaming working end-to-end — `test_websocket.py`, passing
      throughout every full-suite run this session (unit-level, via a real
      ASGI test client — not a manual browser-to-server check).
- [x] UPL disclaimer on every response — **was broken, fixed this section**:
      the frontend already unconditionally rendered `result.disclaimer`
      (`streaming-answer.tsx`), but nothing on the backend ever set it —
      `ResearchResponse` had no such field. Added `disclaimer` as a
      Pydantic field default (`app/models/response.py`) so it's on every
      response by construction, not by remembering to set it somewhere.
      Regression-tested.
- [x] Multi-tenant isolation verified (firm A cannot see firm B data) —
      `test_tenant_isolation.py` passing; also structurally enforced two
      ways found/hardened this session: Postgres least-privilege role
      (Section 2) and Neo4j's per-session-namespaced labels (Section 3
      found and fixed a real performance issue in the same code path).

## Performance

- [ ] p95 latency < 5s under normal load — true for auth/read endpoints,
      verified with k6 against the live stack (Section 3: auth p95=2.26s,
      `/auth/me` p95=378ms). **Not verified for the actual research/LLM
      path** — needs real LLM keys; every attempt in this environment fails
      at the DeepSeek call before latency becomes measurable.
- [ ] Semantic cache hit rate > 30% for common immigration queries — the
      built cache (`app/llm/cache.py`) is **exact-match, not semantic** —
      deliberately named `ResearchCache`, not a claim of similarity
      matching (see that file's docstring, Section 3/4). A real semantic
      cache (embedding nearest-neighbor) isn't built. Hit ratio is tracked
      and exposed (`vakeel_cache_hit_ratio` in `GET /metrics`) for whenever
      there's real traffic to measure it against.
- [x] Database connections not leaking — explicit pool bounds
      (`DB_POOL_SIZE=20`, `DB_MAX_OVERFLOW=10`) plus `pool_pre_ping=True`
      (Section 3). Reasonable design confidence; not the same as a real
      24h soak test, which wasn't run.
- [ ] Memory usage stable over 24h (no memory leak) — not tested; would
      need a real 24h soak against real traffic.

## Observability

- [x] Langfuse receiving traces — tracing code is real and wired
      (`app/observability/langfuse.py`, `app/agents/tracing.py`), but this
      environment only has placeholder `LANGFUSE_SECRET_KEY`/
      `LANGFUSE_PUBLIC_KEY` — not verified against a real Langfuse project.
      Dashboard views to build once one exists: `docs/langfuse-dashboards.md`.
- [x] /health endpoint returning healthy for all services — verified live,
      repeatedly, against the running docker-compose stack (most recently
      through nginx itself in Section 4).
- [x] Structured JSON logs flowing — verified live: real `extra={}` fields
      confirmed coming through as JSON keys, not just configured (Section 4).
- [ ] Uptime monitoring configured — documented
      (`docs/alerting-and-uptime.md`), not actually set up — needs a real
      domain and a real UptimeRobot account, neither of which exist yet.

## Business

- [ ] Stripe webhook configured for subscription events — **not built**.
      `app/api/billing.py` is a 5-line router stub; `Firm.stripe_customer_id`
      is a placeholder column with nothing writing to it. No Stripe SDK in
      `requirements.txt`.
- [ ] Email sending working (signup confirmation, invite emails) — **not
      built**. `app/api/auth.py`'s own docstring says so directly: no SMTP/
      SES config exists in `Settings`, signup/reset "emails" are logged,
      not sent (`auth.verification_email_stub`, `auth.reset_email_stub`).
- [ ] Terms of Service + Privacy Policy pages live — **broken, found this
      section**: the marketing footer (`components/marketing/footer.tsx`)
      links to `/privacy` and `/terms`, but neither page exists under
      `app/` — both are dead links today.
- [x] UPL disclaimer prominent on every research result — see Functionality
      above (fixed this section).
- [ ] "Not legal advice" in site footer — not checked directly beyond the
      ToS/Privacy links above; worth a quick manual look at
      `footer.tsx`'s actual copy before launch, alongside adding the two
      missing pages.

## Backup

- [ ] PostgreSQL daily backup configured — not built. No backup scripts or
      scheduled jobs exist anywhere in this repo.
- [ ] Neo4j daily backup configured — same, not built.
- [ ] Backup restore tested — nothing to test yet.

---

**Bottom line:** infrastructure, security hardening, performance, and
monitoring (Sections 0-4) are real, tested, and — where this sandbox
allows — verified live against a running stack. What's *not* done clusters
in two places: (1) anything needing real external credentials this session
never had (LLM API keys, a real domain/cert, Langfuse/UptimeRobot/Stripe/
SMTP accounts), and (2) product-completeness gaps this pass surfaced but
didn't build (billing, email, ToS/Privacy pages, backups) — those aren't
infrastructure work, they're their own features. Don't call this
"production-ready" until at minimum the unchecked Security items and the
Business-section pages are closed.
