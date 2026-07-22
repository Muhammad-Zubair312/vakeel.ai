#!/bin/bash
# Production deploy: pull -> up -> wait for healthy -> migrate -> smoke test.
# Exit 0 on success, 1 on failure — safe to run as a CI/CD step (see
# .github/workflows/deploy.yml, which is templated but not yet wired to a
# real target; this script is what it would eventually call).
#
# Required env:
#   SMOKE_TEST_PASSWORD  - password for the smoke-test account this script
#                           creates/reuses (see step 5). No default —
#                           deliberately not letting this fall back to a
#                           guessable value.
# Optional env (defaults shown):
#   BASE_URL=http://localhost:8000
#   HEALTH_RETRIES=10
#   HEALTH_WAIT_SECONDS=5
#   SMOKE_TEST_EMAIL=smoke-test@example.com
#   SMOKE_TEST_QUERIES=5
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
HEALTH_RETRIES="${HEALTH_RETRIES:-10}"
HEALTH_WAIT_SECONDS="${HEALTH_WAIT_SECONDS:-5}"
SMOKE_TEST_EMAIL="${SMOKE_TEST_EMAIL:-smoke-test@example.com}"
SMOKE_TEST_QUERIES="${SMOKE_TEST_QUERIES:-5}"
SMOKE_TEST_PASSWORD="${SMOKE_TEST_PASSWORD:?Set SMOKE_TEST_PASSWORD (password for the smoke-test account) before running}"

COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"

log() { echo "[deploy] $*"; }
fail() { echo "[deploy] FAILED: $*" >&2; exit 1; }

for cmd in docker curl jq; do
    command -v "$cmd" >/dev/null 2>&1 || fail "$cmd is required but not found on PATH"
done

log "1/6 Pulling latest images from GHCR..."
$COMPOSE pull || fail "image pull failed"

log "2/6 Starting stack..."
$COMPOSE up -d || fail "docker compose up failed"

log "3/6 Waiting for $BASE_URL/health to report ok (up to $HEALTH_RETRIES attempts, ${HEALTH_WAIT_SECONDS}s apart)..."
healthy=false
for i in $(seq 1 "$HEALTH_RETRIES"); do
    if status=$(curl -fsS "$BASE_URL/health" 2>/dev/null | jq -r '.status' 2>/dev/null) && [ "$status" = "ok" ]; then
        healthy=true
        break
    fi
    log "  attempt $i/$HEALTH_RETRIES: not healthy yet, waiting ${HEALTH_WAIT_SECONDS}s..."
    sleep "$HEALTH_WAIT_SECONDS"
done
if [ "$healthy" != true ]; then
    log "  last response:"
    curl -fsS "$BASE_URL/health" || true
    fail "backend did not report healthy after $HEALTH_RETRIES attempts"
fi
log "  healthy."

# Belt-and-suspenders, not the primary mechanism: the backend container's
# own startup command already runs `alembic upgrade head` before uvicorn
# starts (see docker-compose.yml), so /health reporting ok above already
# implies migrations succeeded — a container that failed to migrate never
# gets that far. alembic upgrade head is idempotent, so re-running it here
# against an already-current schema is a clean no-op; this step exists
# because Section 5's spec calls for an explicit, independently-checkable
# migration step in the deploy script itself, not because it's load-bearing.
log "4/6 Running database migrations..."
$COMPOSE exec -T backend alembic upgrade head || fail "migration failed"

log "5/6 Running $SMOKE_TEST_QUERIES smoke-test research queries..."
signup_response=$(curl -fsS -X POST "$BASE_URL/api/v1/auth/signup" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"$SMOKE_TEST_EMAIL\",\"password\":\"$SMOKE_TEST_PASSWORD\",\"name\":\"Smoke Test\",\"firm_name\":\"Smoke Test Firm\"}" \
    2>/dev/null) || true

access_token=$(echo "$signup_response" | jq -r '.access_token // empty')

if [ -z "$access_token" ]; then
    # Signup fails with 409 if this smoke-test account already exists from a
    # previous deploy — that's expected on every run after the first, log in
    # instead.
    login_response=$(curl -fsS -X POST "$BASE_URL/api/v1/auth/login" \
        -H "Content-Type: application/json" \
        -d "{\"email\":\"$SMOKE_TEST_EMAIL\",\"password\":\"$SMOKE_TEST_PASSWORD\"}") \
        || fail "smoke-test account signup failed and login also failed — check SMOKE_TEST_PASSWORD"
    access_token=$(echo "$login_response" | jq -r '.access_token // empty')
fi
[ -n "$access_token" ] || fail "could not obtain an access token for the smoke-test account"

smoke_queries=(
    "What are the AC21 portability requirements for an H-1B extension?"
    "What is the one-year filing deadline for asylum applications?"
    "What adjustment of status options exist under INA 245(a)?"
    "How is a circuit split identified in immigration case law?"
    "What is required for a PERM labor certification?"
)

failures=0
for i in $(seq 0 $((SMOKE_TEST_QUERIES - 1))); do
    query="${smoke_queries[$((i % ${#smoke_queries[@]}))]}"
    http_code=$(curl -s -o /tmp/smoke_response_$i.json -w '%{http_code}' -X POST "$BASE_URL/api/v1/research/" \
        -H "Content-Type: application/json" \
        -H "Authorization: Bearer $access_token" \
        -d "{\"query\":\"$query\"}")

    if [ "$http_code" = "201" ]; then
        log "  query $((i + 1))/$SMOKE_TEST_QUERIES: ok (201)"
    else
        log "  query $((i + 1))/$SMOKE_TEST_QUERIES: FAILED ($http_code) — $(cat /tmp/smoke_response_$i.json)"
        failures=$((failures + 1))
    fi
    rm -f /tmp/smoke_response_$i.json
done

[ "$failures" -eq 0 ] || fail "$failures/$SMOKE_TEST_QUERIES smoke-test queries failed"

log "6/6 Deploy successful."
exit 0
