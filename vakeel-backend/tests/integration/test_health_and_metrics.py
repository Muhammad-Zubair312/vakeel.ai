"""GET /health, GET /metrics — Section 4 (monitoring)."""

import pytest

pytestmark = pytest.mark.integration


async def test_health_reports_all_checks_ok(api_client) -> None:
    # Absolute URL: /health lives at the app root, not under the
    # api_client fixture's /api/v1 base_url (see conftest.py).
    response = await api_client.get("http://test/health")
    assert response.status_code == 200

    body = response.json()
    assert body["status"] == "ok"
    assert "version" in body
    assert body["uptime_seconds"] >= 0
    assert body["checks"] == {
        "postgres": "ok",
        "neo4j": "ok",
        "redis": "ok",
        "chromadb": "ok",
        "deepseek_api_key": "ok",
        "google_api_key": "ok",
    }


async def test_metrics_returns_prometheus_text_format(api_client) -> None:
    response = await api_client.get("http://test/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    # Spot-check a couple of the metrics this section adds, rather than the
    # full set — proves the endpoint actually wires up prometheus_client's
    # registry instead of just returning 200 with an empty body.
    assert "vakeel_active_sessions" in response.text
    assert "vakeel_cache_hit_ratio" in response.text
