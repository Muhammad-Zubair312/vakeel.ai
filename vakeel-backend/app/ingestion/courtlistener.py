"""Async client for the CourtListener REST API (BIA precedent + circuit
court opinions relevant to US immigration law).

Respects CourtListener's ToS rate limit (1 req/sec), retries 429/503 with
exponential backoff honoring `Retry-After`, and caches successful responses
in Redis for 24 hours to avoid re-fetching the same page across pipeline runs.
"""

import asyncio
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional

import httpx

from app.config import Settings, get_settings
from app.ingestion.models import Opinion

logger = logging.getLogger("vakeel.ingestion.courtlistener")

CACHE_TTL_SECONDS = 24 * 60 * 60
MIN_REQUEST_INTERVAL_SECONDS = 1.0
MAX_RETRIES = 5
_INITIAL_BACKOFF_SECONDS = 1.0

_TAG_PATTERN = re.compile(r"<[^>]+>")


class CourtListenerClient:
    """Thin async wrapper over the CourtListener v3 REST API."""

    BASE_URL = "https://www.courtlistener.com/api/rest/v3"

    def __init__(
        self,
        settings: Optional[Settings] = None,
        redis_client: Optional[Any] = None,
    ):
        self._settings = settings or get_settings()
        self.base_url = self._settings.COURTLISTENER_API_BASE or self.BASE_URL
        self._redis = redis_client  # optional redis.asyncio.Redis; caching is a no-op without it

        headers = {
            "Accept": "application/json",
            "User-Agent": "Vakeel.ai (vakeel@example.com)",
        }
        if self._settings.COURTLISTENER_API_TOKEN:
            headers["Authorization"] = f"Token {self._settings.COURTLISTENER_API_TOKEN}"

        self._client = httpx.AsyncClient(base_url=self.base_url, headers=headers, timeout=30.0)
        self._last_request_at = 0.0
        self._rate_lock = asyncio.Lock()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "CourtListenerClient":
        return self

    async def __aexit__(self, *exc_info: Any) -> None:
        await self.aclose()

    # ------------------------------------------------------------------
    # Low-level request plumbing: rate limiting, retries, caching
    # ------------------------------------------------------------------

    async def _throttle(self) -> None:
        async with self._rate_lock:
            elapsed = time.monotonic() - self._last_request_at
            wait = MIN_REQUEST_INTERVAL_SECONDS - elapsed
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_request_at = time.monotonic()

    @staticmethod
    def _cache_key(path: str, params: Optional[Dict[str, Any]]) -> str:
        return "courtlistener:" + path + ":" + json.dumps(params or {}, sort_keys=True)

    async def _get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        cache_key = self._cache_key(path, params)

        if self._redis is not None:
            cached = await self._redis.get(cache_key)
            if cached:
                return json.loads(cached)

        backoff = _INITIAL_BACKOFF_SECONDS
        for attempt in range(1, MAX_RETRIES + 1):
            await self._throttle()

            try:
                response = await self._client.get(path, params=params)
            except httpx.TransportError as exc:
                if attempt == MAX_RETRIES:
                    raise
                logger.warning(
                    "courtlistener.transport_error", extra={"attempt": attempt, "error": str(exc)}
                )
                await asyncio.sleep(backoff)
                backoff *= 2
                continue

            if response.status_code in (429, 503):
                retry_after = float(response.headers.get("Retry-After", backoff))
                if attempt == MAX_RETRIES:
                    response.raise_for_status()
                logger.warning(
                    "courtlistener.rate_limited",
                    extra={"attempt": attempt, "status": response.status_code, "retry_after": retry_after},
                )
                await asyncio.sleep(retry_after)
                backoff *= 2
                continue

            response.raise_for_status()
            data = response.json()

            if self._redis is not None:
                await self._redis.set(cache_key, json.dumps(data), ex=CACHE_TTL_SECONDS)

            return data

        raise RuntimeError(f"CourtListener request to {path} failed after {MAX_RETRIES} retries")

    async def _paginate(
        self, path: str, params: Dict[str, Any], limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        next_url: Optional[str] = None

        while True:
            data = await self._get(next_url, None) if next_url else await self._get(path, params)

            results.extend(data.get("results", []))
            if limit is not None and len(results) >= limit:
                return results[:limit]

            next_url = data.get("next")
            if not next_url:
                return results

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def search_opinions(
        self,
        query: str,
        court: Optional[str] = None,
        date_after: Optional[str] = None,
        type: str = "o",
        limit: int = 100,
    ) -> List[Opinion]:
        params: Dict[str, Any] = {"q": query, "type": type, "order_by": "score desc"}
        if court:
            params["court"] = court
        if date_after:
            params["filed_after"] = date_after

        raw_results = await self._paginate("/search/", params, limit=limit)
        return [self._to_opinion(item) for item in raw_results]

    async def get_opinion(self, opinion_id: int) -> Opinion:
        data = await self._get(f"/opinions/{opinion_id}/")
        return self._to_opinion(data)

    async def get_bia_precedent_decisions(self, limit: int = 200) -> List[Opinion]:
        """BIA precedent decisions are indexed under the `bia` court identifier
        with a Published precedential status."""
        params = {
            "q": "",
            "type": "o",
            "court": "bia",
            "stat_Published": "on",
            "order_by": "dateFiled desc",
        }
        raw_results = await self._paginate("/search/", params, limit=limit)
        return [self._to_opinion(item) for item in raw_results]

    async def search_immigration_opinions(
        self, circuit: Optional[str] = None, limit: int = 200
    ) -> List[Opinion]:
        query = 'immigration OR "Board of Immigration Appeals" OR "INA" OR visa'
        params: Dict[str, Any] = {"q": query, "type": "o", "order_by": "dateFiled desc"}
        if circuit:
            params["court"] = circuit

        raw_results = await self._paginate("/search/", params, limit=limit)
        return [self._to_opinion(item) for item in raw_results]

    async def get_opinion_text(self, cluster_or_opinion_id: int, raw_data: Optional[Dict[str, Any]] = None) -> str:
        opinion_id = cluster_or_opinion_id
        if raw_data and raw_data.get("opinions"):
            opinion_id = raw_data["opinions"][0].get("id", opinion_id)

        data = await self._get(f"/opinions/{opinion_id}/")
        text = (
            data.get("plain_text")
            or data.get("html_with_citations")
            or data.get("html_lawbox")
            or data.get("html")
            or ""
        )
        if text and "<" in text and ">" in text:
            text = _TAG_PATTERN.sub(" ", text)
        return text

    # ------------------------------------------------------------------

    def _to_opinion(self, data: Dict[str, Any]) -> Opinion:
        """Map a V4 search result or direct opinion dict to Opinion.

        V4 search results embed a nested `opinions` list where each item has:
          - id          → the real opinion endpoint ID
          - snippet     → the full plain-text excerpt
          - download_url → PDF link

        We pull the real opinion ID (not the cluster_id) and the plain_text
        from there so we never need a separate /opinions/{id}/ API call.
        """
        cluster = data.get("cluster") if isinstance(data.get("cluster"), dict) else {}

        # V4 search results wrap individual opinions inside an `opinions` list.
        nested_opinions = data.get("opinions") or []
        first_opinion: Dict[str, Any] = nested_opinions[0] if nested_opinions else {}

        # Prefer the real opinion ID; fall back to cluster_id only as a last resort.
        real_opinion_id = first_opinion.get("id") or data.get("id") or data.get("cluster_id")

        # The search endpoint does not return the full plain_text, only a short snippet.
        # Leave plain_text as None so the ingestion script knows it needs to fetch the full text
        # via the /opinions/{id}/ endpoint.
        plain_text = first_opinion.get("plain_text") or data.get("plain_text")

        return Opinion(
            id=real_opinion_id,
            case_name=data.get("caseName") or data.get("case_name") or cluster.get("case_name") or "Unknown",
            court=data.get("court") or data.get("court_id") or "",
            date_filed=data.get("dateFiled") or data.get("date_filed"),
            citation=self._extract_citation(data),
            absolute_url=data.get("absolute_url"),
            download_url=first_opinion.get("download_url") or data.get("download_url"),
            plain_text=plain_text,
            is_precedential=(
                data.get("status") == "Published" or data.get("precedential_status") == "Published"
            ),
            raw=data,
        )

    @staticmethod
    def _extract_citation(data: Dict[str, Any]) -> Optional[str]:
        citations = data.get("citation") or data.get("citations")
        if isinstance(citations, list) and citations:
            return citations[0]
        if isinstance(citations, str):
            return citations
        return None
