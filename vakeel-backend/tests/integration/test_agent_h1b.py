"""Integration test: a full H-1B portability query through the real
Planner -> Retriever -> Validator agent (build_agent_graph +
run_research_agent), against fake Neo4j/ChromaDB and a fixture DeepSeek —
no live credentials required, but every other layer (LangGraph wiring,
guardrail counters, tool calls, citation verification, subgraph
serialization) is real."""

import pytest

from app.agents.runtime import run_research_agent
from app.graph.context_graph import ContextGraphManager
from app.graph.schema import GraphNode, NodeType
from tests.fixtures.fake_neo4j import FakeDriver
from tests.fixtures.fake_infra import FakeChromaClient, FakeEmbeddings
from tests.fixtures.llm_fixtures import make_fixture_call_llm

pytestmark = pytest.mark.integration

H1B_ANSWER = {
    "answer": (
        "Yes. Under Matter of Simeio Solutions, LLC, 26 I&N Dec. 542 (BIA 2015), a change "
        "in H-1B worksite location is a material change requiring an amended H-1B petition."
    ),
    "citations": [
        {"case_name": "Matter of Simeio Solutions, LLC", "citation_string": "26 I&N Dec. 542", "court": "BIA", "url": None}
    ],
    "confidence": 0.9,
    "caveats": [],
}


@pytest.fixture
def patched_llm(monkeypatch: pytest.MonkeyPatch):
    import app.agents.planner as planner_mod
    import app.agents.validator as validator_mod

    fixture = make_fixture_call_llm(
        planner_response={
            "query_type": "h1b",
            "sub_tasks": ["Determine AC21 portability requirements for a pending I-485"],
            "model_tier": "deepseek-chat",
            "estimated_hops": 1,
        },
        validator_response=H1B_ANSWER,
    )
    monkeypatch.setattr(planner_mod, "call_llm", fixture)
    monkeypatch.setattr(validator_mod, "call_llm", fixture)
    return fixture


async def test_h1b_portability_query_end_to_end(mock_neo4j: FakeDriver, patched_llm) -> None:
    chroma_client = FakeChromaClient()
    chroma_client.collection.seed(
        "bia_decision",
        "Held: An amended or new H-1B petition is required when a petitioner makes a material "
        "change to the terms and conditions of employment, including a change in worksite location.",
        {"source_id": "courtlistener:1001", "title": "Matter of Simeio Solutions, LLC", "doc_type": "bia_decision"},
    )

    kb_graph = ContextGraphManager(mock_neo4j, firm_id="global", session_id="knowledge_base")
    await kb_graph.add_entity(
        GraphNode(
            id="", type=NodeType.ENTITY, label="Matter of Simeio Solutions, LLC",
            properties={"subtype": "bia_decision", "citation": "26 I&N Dec. 542", "source_id": "courtlistener:1001"},
            relevance_score=1.0,
        )
    )

    final_state = await run_research_agent(
        query="If our H-1B employee's worksite changes to a new city, do we need to file an amended petition?",
        firm_id="firm-1", user_id="user-1", session_id="session-1", visa_category="H-1B",
        neo4j_driver=mock_neo4j, chroma_client=chroma_client, embeddings=FakeEmbeddings(),
    )

    assert final_state["query_type"] == "h1b"
    assert final_state["confidence"] >= 0.8
    assert len(final_state["citations"]) == 1
    assert final_state["citations"][0]["case_name"] == "Matter of Simeio Solutions, LLC"
    assert "Matter of Simeio Solutions" in final_state["final_answer"]
    assert "AI-generated legal research support" in final_state["final_answer"]  # UPL disclaimer
    assert len(final_state["reasoning_chain"]) == 3  # planner, retriever, validator — no retrieve_more loop needed
    assert final_state["retrieved_chunks"], "expected at least one retrieved chunk"


async def test_h1b_query_streams_events_through_real_runtime(mock_neo4j: FakeDriver, patched_llm) -> None:
    """Unlike test_websocket.py (which mocks run_research_agent entirely to
    test the relay layer), this exercises the REAL event_sink codepath
    inside app/agents/runtime.py's _run_streaming/_emit_node_events/
    _chunk_words — the graph.astream()-driven path, not graph.ainvoke()."""
    chroma_client = FakeChromaClient()
    chroma_client.collection.seed(
        "bia_decision",
        "Held: An amended or new H-1B petition is required when a petitioner makes a material "
        "change to the terms and conditions of employment, including a change in worksite location.",
        {"source_id": "courtlistener:1001", "title": "Matter of Simeio Solutions, LLC", "doc_type": "bia_decision"},
    )

    kb_graph = ContextGraphManager(mock_neo4j, firm_id="global", session_id="knowledge_base")
    await kb_graph.add_entity(
        GraphNode(
            id="", type=NodeType.ENTITY, label="Matter of Simeio Solutions, LLC",
            properties={"subtype": "bia_decision", "citation": "26 I&N Dec. 542", "source_id": "courtlistener:1001"},
            relevance_score=1.0,
        )
    )

    events = []

    async def event_sink(event: dict) -> None:
        events.append(event)

    final_state = await run_research_agent(
        query="If our H-1B employee's worksite changes to a new city, do we need to file an amended petition?",
        firm_id="firm-3", user_id="user-1", session_id="session-stream", visa_category="H-1B",
        neo4j_driver=mock_neo4j, chroma_client=chroma_client, embeddings=FakeEmbeddings(),
        event_sink=event_sink,
    )

    assert final_state["final_answer"]
    types = [e["type"] for e in events]
    assert "status" in types
    assert "tool_call" in types
    assert "stream" in types  # _chunk_words()-driven word-group streaming
    assert "citations" in types
    # stream chunks should reassemble back to (approximately) the final answer
    streamed_text = "".join(e["token"] for e in events if e["type"] == "stream")
    assert streamed_text.strip() == final_state["final_answer"].strip()


async def test_h1b_query_writes_to_session_context_graph(mock_neo4j: FakeDriver, patched_llm) -> None:
    chroma_client = FakeChromaClient()
    chroma_client.collection.seed(
        "bia_decision", "Held: amended petition required for worksite change.",
        {"source_id": "courtlistener:1001", "title": "Matter of Simeio Solutions, LLC", "doc_type": "bia_decision"},
    )

    await run_research_agent(
        query="Does an H-1B worksite change require an amended petition?",
        firm_id="firm-2", user_id="user-1", session_id="session-2", visa_category="H-1B",
        neo4j_driver=mock_neo4j, chroma_client=chroma_client, embeddings=FakeEmbeddings(),
    )

    session_graph = ContextGraphManager(mock_neo4j, firm_id="firm-2", session_id="session-2")
    node_count = await session_graph.get_node_count()
    assert node_count > 1  # at least the QueryNode plus retrieved chunk(s)
