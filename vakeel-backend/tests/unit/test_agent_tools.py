"""Unit tests for the Retriever's tools (app/agents/tools.py) — each
LangChain @tool built by build_tools(), invoked directly via .ainvoke()
against fake Neo4j/Chroma/embeddings. detect_circuit_split's "split found"
path already gets end-to-end coverage via test_agent_asylum.py; this file
covers the rest, including its "no split" branch."""

from typing import Any, Dict, List

import pytest

from app.agents.tools import build_tools
from app.graph.context_graph import ContextGraphManager
from app.graph.schema import EdgeType, GraphNode, NodeType
from tests.fixtures.fake_infra import FakeChromaCollection, FakeEmbeddings
from tests.fixtures.fake_neo4j import FakeDriver

pytestmark = pytest.mark.unit


@pytest.fixture
def chroma_collection() -> FakeChromaCollection:
    return FakeChromaCollection()


@pytest.fixture
def tool_map(mock_neo4j: FakeDriver, chroma_collection: FakeChromaCollection):
    context_graph = ContextGraphManager(mock_neo4j, firm_id="firm-1", session_id="session-1")
    kb_graph = ContextGraphManager(mock_neo4j, firm_id="global", session_id="knowledge_base")
    tools = build_tools(
        context_graph=context_graph, kb_graph=kb_graph, chroma_collection=chroma_collection, embeddings=FakeEmbeddings()
    )
    return {t.name: t for t in tools}, context_graph, kb_graph


async def test_search_circuit_opinions_filters_by_circuit(tool_map, chroma_collection: FakeChromaCollection) -> None:
    tools, _, _ = tool_map
    chroma_collection.seed("circuit_opinion", "9th circuit holding", {"court": "ca9"})
    chroma_collection.seed("circuit_opinion", "5th circuit holding", {"court": "ca5"})

    result = await tools["search_circuit_opinions"].ainvoke({"query": "AC21 portability", "circuit": "ca9"})

    assert len(result) == 1
    assert result[0]["metadata"]["court"] == "ca9"


async def test_search_circuit_opinions_no_match_falls_back_to_all_hits(tool_map, chroma_collection: FakeChromaCollection) -> None:
    tools, _, _ = tool_map
    chroma_collection.seed("circuit_opinion", "9th circuit holding", {"court": "ca9"})

    result = await tools["search_circuit_opinions"].ainvoke({"query": "AC21 portability", "circuit": "ca11"})

    assert len(result) == 1  # no ca11 hits, so the unfiltered set is returned rather than an empty list


async def test_search_circuit_opinions_filters_by_date_after(tool_map, chroma_collection: FakeChromaCollection) -> None:
    tools, _, _ = tool_map
    chroma_collection.seed("circuit_opinion", "old holding", {"date": "2010-01-01"})
    chroma_collection.seed("circuit_opinion", "new holding", {"date": "2022-01-01"})

    result = await tools["search_circuit_opinions"].ainvoke({"query": "x", "date_after": "2020-01-01"})

    assert len(result) == 1
    assert result[0]["text"] == "new holding"


async def test_get_uscis_policy_found(tool_map, chroma_collection: FakeChromaCollection) -> None:
    tools, _, _ = tool_map
    chroma_collection.seed("uscis_policy", "Chapter 5 adjustment of status text", {"title": "Chapter 5"})

    result = await tools["get_uscis_policy"].ainvoke({"topic": "adjustment of status"})

    assert result["found"] is True
    assert "Chapter 5" in result["text"]


async def test_get_uscis_policy_not_found(tool_map) -> None:
    tools, _, _ = tool_map
    result = await tools["get_uscis_policy"].ainvoke({"topic": "nonexistent topic"})
    assert result["found"] is False


async def test_get_ina_section_found(tool_map, chroma_collection: FakeChromaCollection) -> None:
    tools, _, _ = tool_map
    chroma_collection.seed("ina_statute", "INA 208 asylum eligibility text", {})

    result = await tools["get_ina_section"].ainvoke({"section": "208"})
    assert result["found"] is True


async def test_get_ina_section_not_found(tool_map) -> None:
    tools, _, _ = tool_map
    result = await tools["get_ina_section"].ainvoke({"section": "999"})
    assert result["found"] is False


async def test_get_country_conditions_not_found(tool_map) -> None:
    tools, _, _ = tool_map
    result = await tools["get_country_conditions"].ainvoke({"country": "Honduras"})
    assert result["found"] is False
    assert "not wired" not in result["note"]  # sanity: real note text, not a placeholder typo
    assert "isn't wired" in result["note"]


async def test_get_country_conditions_found(tool_map, chroma_collection: FakeChromaCollection) -> None:
    tools, _, _ = tool_map
    chroma_collection.seed("country_conditions", "Honduras gang violence report", {})

    result = await tools["get_country_conditions"].ainvoke({"country": "Honduras"})
    assert result["found"] is True


async def test_check_bia_precedential_not_in_kb(tool_map) -> None:
    tools, _, _ = tool_map
    result = await tools["check_bia_precedential"].ainvoke({"decision_name": "Matter of Nobody"})
    assert result["valid"] is None
    assert result["note"] == "decision not found in knowledge base"


async def test_check_bia_precedential_valid(tool_map) -> None:
    tools, _, kb_graph = tool_map
    await kb_graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="Matter of Good-Law", properties={"subtype": "bia_decision"})
    )

    result = await tools["check_bia_precedential"].ainvoke({"decision_name": "Matter of Good-Law"})
    assert result == {"valid": True, "superseded_by": None, "vacated": False}


async def test_check_bia_precedential_superseded(tool_map) -> None:
    tools, _, kb_graph = tool_map
    old_id = await kb_graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="Matter of Old-Rule", properties={"subtype": "bia_decision"})
    )
    new_id = await kb_graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="Matter of New-Rule", properties={"subtype": "bia_decision"})
    )
    await kb_graph.add_edge(old_id, new_id, EdgeType.SUPERSEDED_BY)

    result = await tools["check_bia_precedential"].ainvoke({"decision_name": "Matter of Old-Rule"})
    assert result["valid"] is False
    assert result["superseded_by"] == "Matter of New-Rule"


async def test_check_bia_precedential_vacated(tool_map) -> None:
    tools, _, kb_graph = tool_map
    vacated_id = await kb_graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="Matter of Vacated", properties={"subtype": "bia_decision"})
    )
    overturning_id = await kb_graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="Matter of Overturning", properties={"subtype": "bia_decision"})
    )
    await kb_graph.add_edge(overturning_id, vacated_id, EdgeType.OVERTURNS)

    result = await tools["check_bia_precedential"].ainvoke({"decision_name": "Matter of Vacated"})
    assert result["valid"] is False
    assert result["vacated"] is True


async def test_detect_circuit_split_no_split_in_kb(tool_map) -> None:
    tools, _, _ = tool_map
    result = await tools["detect_circuit_split"].ainvoke({"legal_issue": "anything"})
    assert result == {"split_exists": False, "circuits": {}, "key_cases": []}


async def test_update_context_graph_creates_entity_and_chunk_and_edge(tool_map) -> None:
    tools, context_graph, _ = tool_map

    result = await tools["update_context_graph"].ainvoke({
        "nodes": [
            {"ref": "e1", "type": "EntityNode", "label": "Some Case", "properties": {"subtype": "bia_decision"}},
            {"ref": "c1", "type": "ChunkNode", "label": "some chunk text", "properties": {"source": "Some Case"}},
        ],
        "edges": [{"source": "c1", "target": "e1", "type": "supports"}],
    })

    assert result == {"nodes_created": 2, "edges_created": 1}
    assert await context_graph.get_node_count() >= 2


async def test_update_context_graph_skips_unknown_node_and_edge_types(tool_map) -> None:
    tools, _, _ = tool_map

    result = await tools["update_context_graph"].ainvoke({
        "nodes": [{"ref": "bad", "type": "not_a_real_type", "label": "x", "properties": {}}],
        "edges": [{"source": "a", "target": "b", "type": "not_a_real_edge"}],
    })

    assert result == {"nodes_created": 0, "edges_created": 0}
