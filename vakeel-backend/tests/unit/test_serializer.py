"""Unit tests for SubgraphSerializer (app/graph/serializer.py)."""

import pytest

from app.graph.schema import EdgeType, GraphEdge, GraphNode, NodeType
from app.graph.serializer import SubgraphSerializer

pytestmark = pytest.mark.unit


@pytest.fixture
def serializer() -> SubgraphSerializer:
    return SubgraphSerializer()


def test_empty_subgraph_returns_first_turn_message(serializer: SubgraphSerializer) -> None:
    output = serializer.serialize([], [])
    assert "first turn" in output.lower()
    assert "## Current Knowledge Graph" in output


def test_entities_section_includes_subtype_and_citation(serializer: SubgraphSerializer) -> None:
    entity = GraphNode(
        id="e1", type=NodeType.ENTITY, label="Matter of Simeio Solutions, LLC",
        properties={"subtype": "bia_decision", "citation": "26 I&N Dec. 542"}, relevance_score=1.0,
    )
    output = serializer.serialize([entity], [])

    assert "### Legal Entities Discovered:" in output
    assert "[BIA Decision] Matter of Simeio Solutions, LLC (26 I&N Dec. 542)" in output


def test_unknown_subtype_falls_back_to_title_case(serializer: SubgraphSerializer) -> None:
    entity = GraphNode(
        id="e1", type=NodeType.ENTITY, label="Some Statute", properties={"subtype": "custom_thing"}, relevance_score=1.0,
    )
    output = serializer.serialize([entity], [])
    assert "[Custom Thing] Some Statute" in output


def test_forward_edge_shows_establishes_standard(serializer: SubgraphSerializer) -> None:
    entity = GraphNode(id="e1", type=NodeType.ENTITY, label="Matter of Simeio Solutions, LLC", properties={"subtype": "bia_decision"})
    target = GraphNode(id="e2", type=NodeType.ENTITY, label="H-1B portability standard", properties={"subtype": "bia_decision"})
    edge = GraphEdge(source_id="e1", target_id="e2", type=EdgeType.ESTABLISHES_STANDARD)

    output = serializer.serialize([entity, target], [edge])

    assert "→ establishes_standard: H-1B portability standard" in output


def test_incoming_cites_edge_shows_cited_by(serializer: SubgraphSerializer) -> None:
    entity = GraphNode(id="e1", type=NodeType.ENTITY, label="Matter of Simeio Solutions, LLC", properties={"subtype": "bia_decision"})
    citer = GraphNode(id="e2", type=NodeType.ENTITY, label="9th Circuit 2022 Opinion", properties={"subtype": "circuit_opinion"})
    edge = GraphEdge(source_id="e2", target_id="e1", type=EdgeType.CITES)

    output = serializer.serialize([entity, citer], [edge])

    assert "→ cited_by: [9th Circuit 2022 Opinion]" in output


def test_edge_without_reverse_verb_is_omitted_on_incoming_side(serializer: SubgraphSerializer) -> None:
    # ESTABLISHES_STANDARD has no entry in _REVERSE_EDGE_VERBS, so it should
    # only render on the outgoing side, never as a fabricated incoming line.
    source = GraphNode(id="e1", type=NodeType.ENTITY, label="Source Case", properties={"subtype": "bia_decision"})
    target = GraphNode(id="e2", type=NodeType.ENTITY, label="Target Case", properties={"subtype": "bia_decision"})
    edge = GraphEdge(source_id="e1", target_id="e2", type=EdgeType.ESTABLISHES_STANDARD)

    output = serializer.serialize([source, target], [edge])
    target_section_line = [line for line in output.splitlines() if "Target Case" in line and line.startswith("- [")]
    # Target Case's own entity block should have no incoming arrow line.
    assert target_section_line  # sanity: Target Case does have its own header
    lines = output.splitlines()
    target_idx = lines.index(target_section_line[0])
    following = lines[target_idx + 1 : target_idx + 2]
    assert not any("→" in line for line in following)


def test_chunks_section_shows_relevance_and_truncates(serializer: SubgraphSerializer) -> None:
    long_text = "A" * 500
    chunk = GraphNode(
        id="c1", type=NodeType.CHUNK, label=long_text,
        properties={"source": "USCIS PM-602-0120.1", "text": long_text}, relevance_score=0.94,
    )
    output = serializer.serialize([chunk], [])

    assert "### Retrieved Evidence:" in output
    assert "[Chunk from USCIS PM-602-0120.1]" in output
    assert "relevance: 0.94" in output
    # Truncated with an ellipsis, not the full 500 characters.
    assert "A" * 500 not in output
    assert "…" in output


def test_reasoning_section_is_numbered_by_step(serializer: SubgraphSerializer) -> None:
    step2 = GraphNode(id="r2", type=NodeType.REASONING, label="", properties={"step": 2, "action": "search", "finding": "found precedent"})
    step1 = GraphNode(id="r1", type=NodeType.REASONING, label="", properties={"step": 1, "action": "classify", "finding": "H-1B query"})

    output = serializer.serialize([step2, step1], [])  # deliberately out of order

    idx1 = output.index("1. classify: H-1B query")
    idx2 = output.index("2. search: found precedent")
    assert idx1 < idx2


def test_circuit_split_section_renders(serializer: SubgraphSerializer) -> None:
    ninth = GraphNode(id="c1", type=NodeType.ENTITY, label="9th Circuit Opinion", properties={"subtype": "circuit_opinion"})
    fifth = GraphNode(id="c2", type=NodeType.ENTITY, label="5th Circuit Opinion", properties={"subtype": "circuit_opinion"})
    edge = GraphEdge(source_id="c1", target_id="c2", type=EdgeType.CIRCUIT_SPLIT_WITH, properties={"issue": "portability scope"})

    output = serializer.serialize([ninth, fifth], [edge])

    assert "### Circuit Information:" in output
    assert "Circuit split detected: 9th Circuit Opinion vs 5th Circuit Opinion on portability scope" in output


def test_sections_omitted_when_no_relevant_nodes(serializer: SubgraphSerializer) -> None:
    chunk = GraphNode(id="c1", type=NodeType.CHUNK, label="text", properties={"source": "x", "text": "text"}, relevance_score=0.5)
    output = serializer.serialize([chunk], [])

    assert "### Legal Entities Discovered:" not in output
    assert "### Reasoning So Far:" not in output
    assert "### Circuit Information:" not in output
    assert "### Retrieved Evidence:" in output


def test_output_ends_with_usage_instruction(serializer: SubgraphSerializer) -> None:
    entity = GraphNode(id="e1", type=NodeType.ENTITY, label="Case", properties={"subtype": "bia_decision"})
    output = serializer.serialize([entity], [])
    assert output.strip().endswith("Use this knowledge when formulating your response.")
