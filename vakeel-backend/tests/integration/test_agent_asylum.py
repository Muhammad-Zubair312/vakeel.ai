"""Integration test: an asylum one-year filing bar query through the real
agent, including a genuine circuit-split detection path (unlike the H-1B
test, which has none) — exercises detect_circuit_split end to end."""

import pytest

from app.agents.runtime import run_research_agent
from app.graph.context_graph import ContextGraphManager
from app.graph.schema import EdgeType, GraphNode, NodeType
from tests.fixtures.fake_neo4j import FakeDriver
from tests.fixtures.fake_infra import FakeChromaClient, FakeEmbeddings
from tests.fixtures.llm_fixtures import make_fixture_call_llm

pytestmark = pytest.mark.integration

ASYLUM_ANSWER = {
    "answer": (
        "The one-year filing bar under INA § 208(a)(2)(D) has two exceptions: extraordinary "
        "circumstances and changed circumstances materially affecting eligibility, per 8 CFR 208.4(a)."
    ),
    "citations": [
        {"case_name": "Matter of T-M-H-", "citation_string": "25 I&N Dec. 193", "court": "BIA", "url": None}
    ],
    "confidence": 0.85,
    "caveats": [],
}


@pytest.fixture
def patched_llm(monkeypatch: pytest.MonkeyPatch):
    import app.agents.planner as planner_mod
    import app.agents.validator as validator_mod

    fixture = make_fixture_call_llm(
        planner_response={
            "query_type": "asylum",
            "sub_tasks": ["Identify exceptions to the one-year asylum filing bar"],
            "model_tier": "deepseek-reasoner",
            "estimated_hops": 2,
        },
        validator_response=ASYLUM_ANSWER,
    )
    monkeypatch.setattr(planner_mod, "call_llm", fixture)
    monkeypatch.setattr(validator_mod, "call_llm", fixture)
    return fixture


async def test_asylum_one_year_bar_query_end_to_end(mock_neo4j: FakeDriver, patched_llm) -> None:
    chroma_client = FakeChromaClient()
    chroma_client.collection.seed(
        "bia_decision",
        "Held: changed circumstances materially affecting eligibility excuse late filing under INA 208(a)(2)(D).",
        {"source_id": "courtlistener:2001", "title": "Matter of T-M-H-", "doc_type": "bia_decision"},
    )

    kb_graph = ContextGraphManager(mock_neo4j, firm_id="global", session_id="knowledge_base")
    await kb_graph.add_entity(
        GraphNode(
            id="", type=NodeType.ENTITY, label="Matter of T-M-H-",
            properties={"subtype": "bia_decision", "citation": "25 I&N Dec. 193", "source_id": "courtlistener:2001"},
        )
    )

    final_state = await run_research_agent(
        query="What are the exceptions to the one-year asylum filing bar?",
        firm_id="firm-1", user_id="user-1", session_id="session-asylum", visa_category="asylum",
        neo4j_driver=mock_neo4j, chroma_client=chroma_client, embeddings=FakeEmbeddings(),
    )

    assert final_state["query_type"] == "asylum"
    assert final_state["model_tier"] == "deepseek-reasoner"
    assert "changed circumstances" in final_state["final_answer"]
    assert final_state["citations"][0]["case_name"] == "Matter of T-M-H-"


async def test_asylum_query_detects_seeded_circuit_split(mock_neo4j: FakeDriver, patched_llm) -> None:
    """When the shared knowledge base has a CIRCUIT_SPLIT_WITH edge, the
    Retriever's detect_circuit_split tool should surface it in state."""
    chroma_client = FakeChromaClient()
    kb_graph = ContextGraphManager(mock_neo4j, firm_id="global", session_id="knowledge_base")

    ninth = await kb_graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="9th Circuit — Broad Changed-Circumstances Reading", properties={"subtype": "circuit_opinion"})
    )
    fifth = await kb_graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="5th Circuit — Narrow Changed-Circumstances Reading", properties={"subtype": "circuit_opinion"})
    )
    await kb_graph.add_edge(
        ninth, fifth, EdgeType.CIRCUIT_SPLIT_WITH,
        detail="asylum one-year filing bar changed circumstances exception",
    )

    final_state = await run_research_agent(
        query="What are the exceptions to the one-year asylum filing bar?",
        firm_id="firm-2", user_id="user-1", session_id="session-asylum-split", visa_category="asylum",
        neo4j_driver=mock_neo4j, chroma_client=chroma_client, embeddings=FakeEmbeddings(),
    )

    circuit_split = final_state.get("circuit_split")
    assert circuit_split is not None
    assert circuit_split["split_exists"] is True
    assert "9th Circuit" in circuit_split["circuits"]["broad"]
    assert "5th Circuit" in circuit_split["circuits"]["narrow"]
