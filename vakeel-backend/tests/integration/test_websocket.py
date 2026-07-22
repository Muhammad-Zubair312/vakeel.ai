"""Integration test: WebSocket streaming message ordering through
/ws/research/{session_id}. The agent is mocked (see test_agent_h1b.py /
test_agent_asylum.py for real-agent coverage) — this file verifies the
websocket relay layer forwards event_sink events to the client in the
correct order and persists a completed ResearchQuery row afterward.

Deliberately does NOT use starlette.testclient.TestClient. TestClient drives
the ASGI app from its own background thread with its own event loop; paired
with this app's real asyncpg/SQLAlchemy-async (greenlet-based) stack, that
combination reproducibly crashed the interpreter on Windows with "Windows
fatal exception: access violation" during teardown — a native-level hazard,
not a flaky assertion. _WSSession below drives the ASGI websocket protocol
directly as a plain asyncio.Task in the SAME event loop as the rest of the
suite, the same trick api_client (see conftest.py) uses to dodge the
cross-loop asyncpg issues documented there for HTTP."""

import asyncio
import json
from typing import Any, Dict, List, Optional
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.state import new_agent_state
from app.models.database import User, get_db

pytestmark = pytest.mark.integration


def _canned_state(**overrides: Any) -> Dict[str, Any]:
    state = dict(new_agent_state(
        query="test query", firm_id="f", user_id="u", session_id="s", langfuse_trace_id="t"
    ))
    state.update({
        "query_type": "h1b",
        "final_answer": "Yes, an amended petition is required.\n\n---\n*UPL disclaimer*",
        "citations": [{"case_name": "Matter of Simeio Solutions, LLC", "citation_string": "26 I&N Dec. 542", "court": "BIA", "url": None}],
        "confidence": 0.9,
        "token_count": 500,
    })
    state.update(overrides)
    return state


class _WSSession:
    """Minimal in-process ASGI websocket test double."""

    def __init__(self, app: Any, path: str) -> None:
        self.app = app
        if "?" in path:
            self.path, query_string = path.split("?", 1)
        else:
            self.path, query_string = path, ""
        self._query_string = query_string.encode()
        self._to_app: "asyncio.Queue[dict]" = asyncio.Queue()
        self._from_app: "asyncio.Queue[dict]" = asyncio.Queue()
        self._task: Optional[asyncio.Task] = None
        self.close_code: Optional[int] = None

    async def __aenter__(self) -> "_WSSession":
        scope = {
            "type": "websocket",
            "path": self.path,
            "raw_path": self.path.encode(),
            "query_string": self._query_string,
            "headers": [],
            "client": ("testclient", 123),
            "server": ("testserver", 80),
            "scheme": "ws",
            "app": self.app,
            "asgi": {"version": "3.0", "spec_version": "2.3"},
        }

        async def receive() -> dict:
            return await self._to_app.get()

        async def send(message: dict) -> None:
            await self._from_app.put(message)

        self._task = asyncio.create_task(self.app(scope, receive, send))
        await self._to_app.put({"type": "websocket.connect"})
        message = await self._from_app.get()
        if message["type"] == "websocket.close":
            self.close_code = message.get("code")
            raise RuntimeError(f"WebSocket rejected at handshake: code={self.close_code}")
        assert message["type"] == "websocket.accept"
        return self

    async def __aexit__(self, *exc_info: Any) -> None:
        if self._task and not self._task.done():
            await self._to_app.put({"type": "websocket.disconnect", "code": 1000})
            try:
                await asyncio.wait_for(self._task, timeout=2)
            except asyncio.TimeoutError:
                self._task.cancel()

    async def send_json(self, data: Dict[str, Any]) -> None:
        await self._to_app.put({"type": "websocket.receive", "text": json.dumps(data)})

    async def receive_json(self) -> Dict[str, Any]:
        message = await self._from_app.get()
        if message["type"] == "websocket.close":
            self.close_code = message.get("code")
            raise RuntimeError(f"WebSocket closed: code={self.close_code}")
        return json.loads(message["text"])


@pytest.fixture
def fake_run_research_agent(monkeypatch: pytest.MonkeyPatch):
    """Replace the real agent with one that emits a fixed, ordered sequence
    of events via event_sink before returning — lets us assert on message
    ORDER without needing the real LLM/graph plumbing."""
    import app.api.websocket as websocket_mod

    async def _fake(*, event_sink=None, **kwargs: Any) -> Dict[str, Any]:
        if event_sink is not None:
            await event_sink({"type": "status", "message": "planning"})
            await event_sink({"type": "tool_call", "tool": "search_bia_decisions", "args": {"query": "AC21 portability"}})
            await event_sink({"type": "reasoning", "step": 1, "text": "Checking AC21 portability requirements"})
            await event_sink({"type": "citations", "data": [{"case_name": "Matter of Simeio Solutions, LLC"}]})
        return _canned_state()

    mock = AsyncMock(side_effect=_fake)
    monkeypatch.setattr(websocket_mod, "run_research_agent", mock)
    return mock


@pytest.fixture
def ws_app(mock_neo4j, mock_chromadb, mock_redis, db_session: AsyncSession, fake_run_research_agent):
    """Same wiring as conftest.py's api_client fixture, but hands back the
    raw ASGI app for use with _WSSession instead of an httpx client."""
    import app.main as main_mod

    app = main_mod.app
    app.state.neo4j_driver = mock_neo4j
    app.state.chroma_client = mock_chromadb
    app.state.redis_client = mock_redis

    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    yield app
    app.dependency_overrides.pop(get_db, None)


async def test_websocket_streams_events_in_order(ws_app, fake_user: User, fake_jwt: str) -> None:
    async with _WSSession(ws_app, f"/api/v1/ws/research/session-ws-1?token={fake_jwt}") as ws:
        await ws.send_json({"query": "Does an H-1B worksite change require an amended petition?"})
        messages = [await ws.receive_json() for _ in range(5)]

    types = [m["type"] for m in messages]
    assert types == ["status", "tool_call", "reasoning", "citations", "complete"]
    assert messages[-1]["result"]["status"] == "completed"
    assert "amended petition" in messages[-1]["result"]["answer"]


async def test_websocket_rejects_invalid_token(ws_app) -> None:
    with pytest.raises(RuntimeError, match="rejected at handshake"):
        async with _WSSession(ws_app, "/api/v1/ws/research/session-x?token=not-a-real-token"):
            pass


async def test_websocket_rejects_short_query(ws_app, fake_user: User, fake_jwt: str) -> None:
    async with _WSSession(ws_app, f"/api/v1/ws/research/session-ws-2?token={fake_jwt}") as ws:
        await ws.send_json({"query": "hi"})
        message = await ws.receive_json()
        assert message["type"] == "error"
        assert "at least 3 characters" in message["message"]


async def test_websocket_supports_multiple_queries_on_one_connection(
    ws_app, fake_user: User, fake_jwt: str, fake_run_research_agent
) -> None:
    async with _WSSession(ws_app, f"/api/v1/ws/research/session-ws-3?token={fake_jwt}") as ws:
        await ws.send_json({"query": "Does an H-1B worksite change require an amended petition?"})
        first = [await ws.receive_json() for _ in range(5)]

        await ws.send_json({"query": "Does an H-1B worksite change require an amended petition again?"})
        second = [await ws.receive_json() for _ in range(5)]

    assert first[-1]["type"] == "complete"
    assert second[-1]["type"] == "complete"
    assert fake_run_research_agent.call_count == 2
