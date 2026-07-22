"""Unit tests for ContextGraphManager (app/graph/context_graph.py), against
the in-memory FakeDriver — no real Neo4j required."""

import pytest

from app.graph.context_graph import ContextGraphManager
from app.graph.schema import EdgeType, GraphNode, NodeType
from tests.fixtures.fake_neo4j import FakeDriver

pytestmark = pytest.mark.unit


@pytest.fixture
def graph(mock_neo4j: FakeDriver) -> ContextGraphManager:
    return ContextGraphManager(mock_neo4j, firm_id="firm-1", session_id="session-1")


async def test_add_entity_creates_node(graph: ContextGraphManager) -> None:
    await graph.initialize_session("test query")
    entity_id = await graph.add_entity(
        GraphNode(
            id="", type=NodeType.ENTITY, label="Matter of Simeio Solutions, LLC",
            properties={"subtype": "bia_decision", "citation": "26 I&N Dec. 542"}, relevance_score=1.0,
        )
    )
    assert entity_id
    node = await graph.get_node(entity_id)
    assert node is not None
    assert node.label == "Matter of Simeio Solutions, LLC"
    assert node.properties["citation"] == "26 I&N Dec. 542"


async def test_add_entity_deduplicates_by_name_and_subtype(graph: ContextGraphManager) -> None:
    await graph.initialize_session("test query")
    node = GraphNode(
        id="", type=NodeType.ENTITY, label="Matter of Simeio Solutions, LLC",
        properties={"subtype": "bia_decision"}, relevance_score=0.5,
    )
    first_id = await graph.add_entity(node)

    node.relevance_score = 0.9
    second_id = await graph.add_entity(node)

    assert first_id == second_id
    stored = await graph.get_node(first_id)
    assert stored.relevance_score == 0.9  # bumped to the higher of the two


async def test_add_chunk_links_to_matching_entity(graph: ContextGraphManager) -> None:
    await graph.initialize_session("test query")
    entity_id = await graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="Matter of Simeio Solutions, LLC",
                   properties={"subtype": "bia_decision"}, relevance_score=1.0)
    )
    chunk_id = await graph.add_chunk("Held: portability requires...", source="Matter of Simeio Solutions, LLC", relevance=0.9)

    edges = await graph.get_edges_for_node(chunk_id, direction="outgoing")
    assert any(e.type == EdgeType.SUPPORTS and e.target_id == entity_id for e in edges)


async def test_add_edge_and_get_edges_for_node(graph: ContextGraphManager) -> None:
    await graph.initialize_session("test query")
    a = await graph.add_entity(GraphNode(id="", type=NodeType.ENTITY, label="Case A", properties={"subtype": "bia_decision"}))
    b = await graph.add_entity(GraphNode(id="", type=NodeType.ENTITY, label="Case B", properties={"subtype": "bia_decision"}))
    await graph.add_edge(a, b, EdgeType.CITES, detail="Case A cites Case B")

    outgoing = await graph.get_edges_for_node(a, direction="outgoing")
    incoming = await graph.get_edges_for_node(b, direction="incoming")

    assert len(outgoing) == 1 and outgoing[0].type == EdgeType.CITES and outgoing[0].target_id == b
    assert len(incoming) == 1 and incoming[0].source_id == a
    assert outgoing[0].properties.get("detail") == "Case A cites Case B"


async def test_get_edges_by_type(graph: ContextGraphManager) -> None:
    await graph.initialize_session("test query")
    a = await graph.add_entity(GraphNode(id="", type=NodeType.ENTITY, label="9th Cir. Case", properties={"subtype": "circuit_opinion"}))
    b = await graph.add_entity(GraphNode(id="", type=NodeType.ENTITY, label="5th Cir. Case", properties={"subtype": "circuit_opinion"}))
    await graph.add_edge(a, b, EdgeType.CIRCUIT_SPLIT_WITH, issue="portability scope")

    splits = await graph.get_edges_by_type(EdgeType.CIRCUIT_SPLIT_WITH)
    assert len(splits) == 1
    assert splits[0].source_id == a and splits[0].target_id == b


async def test_get_relevant_subgraph_bfs_reaches_connected_nodes(graph: ContextGraphManager) -> None:
    query_id = await graph.initialize_session("H-1B portability question")
    entity_id = await graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="Matter of Simeio Solutions, LLC",
                   properties={"subtype": "bia_decision"}, relevance_score=1.0)
    )
    await graph.add_chunk("Held: ...", source="Matter of Simeio Solutions, LLC", relevance=0.9)

    subgraph = await graph.get_relevant_subgraph(query_embedding=[], max_nodes=20)
    node_ids = {n.id for n in subgraph}

    assert entity_id in node_ids
    assert query_id not in node_ids  # the query node itself is excluded


async def test_get_relevant_subgraph_empty_before_any_content(graph: ContextGraphManager) -> None:
    await graph.initialize_session("no evidence yet")
    subgraph = await graph.get_relevant_subgraph(query_embedding=[], max_nodes=20)
    assert subgraph == []


async def test_prune_stale_nodes_removes_low_relevance_only(graph: ContextGraphManager) -> None:
    await graph.initialize_session("test query")
    await graph.add_entity(GraphNode(id="", type=NodeType.ENTITY, label="Stale Case", properties={"subtype": "bia_decision"}, relevance_score=0.1))
    await graph.add_entity(GraphNode(id="", type=NodeType.ENTITY, label="Fresh Case", properties={"subtype": "bia_decision"}, relevance_score=0.9))

    removed = await graph.prune_stale_nodes(min_relevance=0.3)

    assert removed == 1
    remaining = await graph.list_nodes(NodeType.ENTITY, limit=10)
    assert {n.label for n in remaining} == {"Fresh Case"}


async def test_find_node_by_property(graph: ContextGraphManager) -> None:
    await graph.initialize_session("test query")
    entity_id = await graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="Matter of X", properties={"subtype": "bia_decision", "source_id": "cl:123"})
    )

    found = await graph.find_node_by_property(NodeType.ENTITY, "source_id", "cl:123")
    missing = await graph.find_node_by_property(NodeType.ENTITY, "source_id", "cl:does-not-exist")

    assert found == entity_id
    assert missing is None


async def test_clear_session_removes_all_nodes(graph: ContextGraphManager) -> None:
    await graph.initialize_session("test query")
    await graph.add_entity(GraphNode(id="", type=NodeType.ENTITY, label="Case A", properties={"subtype": "bia_decision"}))
    assert await graph.get_node_count() > 0

    await graph.clear_session()

    assert await graph.get_node_count() == 0


async def test_namespace_isolation_between_firms(mock_neo4j: FakeDriver) -> None:
    """Two ContextGraphManagers for different firms sharing the same Neo4j
    driver must never see each other's nodes — the core multi-tenant
    guarantee from Section 1."""
    graph_a = ContextGraphManager(mock_neo4j, firm_id="firm-a", session_id="s1")
    graph_b = ContextGraphManager(mock_neo4j, firm_id="firm-b", session_id="s1")

    await graph_a.initialize_session("tenant A probe")
    await graph_a.add_entity(GraphNode(id="", type=NodeType.ENTITY, label="Tenant A Secret", properties={"subtype": "bia_decision"}))

    leaked = await graph_b.find_node_by_property(NodeType.ENTITY, "name", "Tenant A Secret")
    assert leaked is None
    assert await graph_b.get_node_count() == 0
    assert await graph_a.get_node_count() == 2  # the QueryNode from initialize_session() + the one entity
