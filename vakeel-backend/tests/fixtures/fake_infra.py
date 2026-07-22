"""Fakes for ChromaDB, embeddings, and Redis — the other three pieces of
live infrastructure the agent/API layers need, alongside fake_neo4j.py."""

import fnmatch
from typing import Any, Dict, List, Optional, Tuple


class FakeChromaCollection:
    """In-memory vector "search" — stores (text, metadata) tuples per
    doc_type and returns them verbatim regardless of the query embedding
    (there's no real similarity math; tests control relevance by seeding
    only the documents they want a given call to find)."""

    def __init__(self) -> None:
        self._docs: Dict[str, List[tuple]] = {}

    def seed(self, doc_type: str, text: str, metadata: Dict[str, Any], distance: float = 0.1) -> None:
        self._docs.setdefault(doc_type, []).append((text, metadata, distance))

    async def query(
        self, query_embeddings: List[List[float]], n_results: int = 5, where: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        doc_type = (where or {}).get("doc_type")
        entries = self._docs.get(doc_type, [])[:n_results]
        return {
            "documents": [[e[0] for e in entries]],
            "metadatas": [[e[1] for e in entries]],
            "distances": [[e[2] for e in entries]],
        }

    async def upsert(self, **kwargs: Any) -> None:
        # Ingestion pipeline path — not exercised by agent-focused tests,
        # but present so a FakeChromaClient can stand in for that too.
        pass


class FakeChromaClient:
    def __init__(self, collection: Optional[FakeChromaCollection] = None) -> None:
        self.collection = collection or FakeChromaCollection()

    async def get_or_create_collection(self, name: str) -> FakeChromaCollection:
        return self.collection

    async def heartbeat(self) -> int:
        return 1


class FakeEmbeddings:
    """Stands in for GoogleGenerativeAIEmbeddings — that's a pydantic model
    with a locked-down __setattr__, so it can't be monkeypatched in-place;
    swap the whole object instead via run_research_agent(embeddings=...)."""

    async def aembed_query(self, text: str) -> List[float]:
        return [0.01] * 8

    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        return [[0.01 * i] * 8 for i in range(len(texts))]


class FakeRedis:
    """Minimal in-memory stand-in for redis.asyncio.Redis — covers the
    subset of the API used across auth (refresh/reset tokens), the research
    cache, and RateLimitMiddleware's sliding-window sorted set."""

    def __init__(self) -> None:
        self._kv: Dict[str, str] = {}
        self._zsets: Dict[str, Dict[str, float]] = {}

    async def get(self, key: str) -> Optional[str]:
        return self._kv.get(key)

    async def set(self, key: str, value: str, ex: Optional[int] = None) -> None:
        self._kv[key] = value

    async def delete(self, key: str) -> None:
        self._kv.pop(key, None)

    async def exists(self, key: str) -> bool:
        return key in self._kv

    async def incrbyfloat(self, key: str, amount: float) -> float:
        current = float(self._kv.get(key, "0") or "0")
        current += amount
        self._kv[key] = str(current)
        return current

    async def ping(self) -> bool:
        return True

    async def scan(self, cursor: int, match: str = "*", count: int = 10) -> Tuple[int, List[str]]:
        # No real pagination needed for test-sized data — one page, cursor
        # always returns to 0 (real Redis's "scan complete" signal).
        return 0, [k for k in self._kv if fnmatch.fnmatch(k, match)]

    async def aclose(self) -> None:
        return None

    async def zremrangebyscore(self, key: str, min_: float, max_: float) -> None:
        z = self._zsets.get(key, {})
        self._zsets[key] = {m: s for m, s in z.items() if not (min_ <= s <= max_)}

    async def zcard(self, key: str) -> int:
        return len(self._zsets.get(key, {}))

    async def zadd(self, key: str, mapping: Dict[str, float]) -> None:
        self._zsets.setdefault(key, {}).update(mapping)

    async def expire(self, key: str, seconds: int) -> bool:
        return True
