// Vakeel.ai load test — matches Section 3's spec: 50 VUs, 5 research
// queries each, over a 10-minute window. Run as specified:
//
//   docker run --rm -i --network vakeel-ai_default \
//     -e BASE_URL=http://backend:8000 grafana/k6 run - < k6/load-test.js
//
// Override scale for a quicker/lighter local run, e.g.:
//   docker run --rm -i --network vakeel-ai_default \
//     -e BASE_URL=http://backend:8000 -e VUS=5 -e ITERATIONS=2 -e MAX_DURATION=2m \
//     grafana/k6 run - < k6/load-test.js
//
// IMPORTANT — read before trusting the research_* numbers: this environment
// only has placeholder DeepSeek/Google/Anthropic API keys (see
// vakeel-backend/.env), so every POST /research call fails at the LLM-call
// step inside the agent pipeline, caught by research.py's catch-all and
// returned as a clean HTTP 500 — that's expected here, not an infra
// regression. The auth_* and me_* metrics are the meaningful signal in this
// environment; research_* becomes meaningful once real LLM keys are
// configured, without any change to this script.

import http from "k6/http";
import { check, sleep } from "k6";
import { Trend, Rate } from "k6/metrics";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";
const VUS = Number(__ENV.VUS || 50);
const ITERATIONS = Number(__ENV.ITERATIONS || 5);
const MAX_DURATION = __ENV.MAX_DURATION || "10m";

const authDuration = new Trend("auth_duration_ms");
const meDuration = new Trend("me_duration_ms");
const researchDuration = new Trend("research_duration_ms");
const researchFailureRate = new Rate("research_failure_rate");

export const options = {
  scenarios: {
    research_users: {
      executor: "per-vu-iterations",
      vus: VUS,
      iterations: ITERATIONS,
      maxDuration: MAX_DURATION,
    },
  },
  thresholds: {
    // The spec's actual targets — scoped to endpoints that don't depend on
    // real LLM credentials in this environment (see file header).
    "auth_duration_ms": ["p(95)<5000"],
    "me_duration_ms": ["p(95)<5000"],
    "http_req_failed{endpoint:auth}": ["rate<0.01"],
    "http_req_failed{endpoint:me}": ["rate<0.01"],
    // Deliberately no threshold on research_duration_ms/research_failure_rate
    // here — see file header. They're still recorded and printed in the
    // summary so the harness's behavior under concurrent failing requests
    // (no crashes, no connection-pool exhaustion, clean 500s) is visible.
  },
};

function uniqueEmail() {
  // example.com, not .local — email-validator (backend's EmailStr) rejects
  // .local as an RFC 6761 reserved/special-use TLD.
  return `k6-loadtest-vu${__VU}-iter${__ITER}-${Date.now()}@example.com`;
}

export default function () {
  // Each iteration signs up a fresh firm/user — simplest way to get a valid
  // token per request without a shared pre-seeded fixture. Cleaned up after
  // the run (see the DELETE FROM firms WHERE name LIKE 'k6 Load Test%').
  const signupRes = http.post(
    `${BASE_URL}/api/v1/auth/signup`,
    JSON.stringify({
      email: uniqueEmail(),
      password: "LoadTest123456!",
      name: "K6 Load Test",
      firm_name: `k6 Load Test Firm ${__VU}-${__ITER}-${Date.now()}`,
    }),
    { headers: { "Content-Type": "application/json" }, tags: { endpoint: "auth" } }
  );
  authDuration.add(signupRes.timings.duration);
  check(signupRes, { "signup succeeded": (r) => r.status === 201 });

  if (signupRes.status !== 201) {
    sleep(1);
    return;
  }
  const accessToken = signupRes.json("access_token");
  const authHeaders = { headers: { Authorization: `Bearer ${accessToken}` }, tags: { endpoint: "me" } };

  const meRes = http.get(`${BASE_URL}/api/v1/auth/me`, authHeaders);
  meDuration.add(meRes.timings.duration);
  check(meRes, { "me succeeded": (r) => r.status === 200 });

  const researchRes = http.post(
    `${BASE_URL}/api/v1/research/`,
    JSON.stringify({ query: "What are the AC21 portability requirements for an H-1B extension?" }),
    {
      headers: { Authorization: `Bearer ${accessToken}`, "Content-Type": "application/json" },
      tags: { endpoint: "research" },
    }
  );
  researchDuration.add(researchRes.timings.duration);
  researchFailureRate.add(researchRes.status !== 201);
  check(researchRes, { "research returned a response at all": (r) => r.status !== 0 });

  sleep(Math.max(1, MAX_DURATION.endsWith("m") ? (parseInt(MAX_DURATION) * 60) / ITERATIONS / 2 : 1));
}
