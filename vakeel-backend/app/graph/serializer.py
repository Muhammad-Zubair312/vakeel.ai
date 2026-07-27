"""Serialize a retrieved subgraph into structured prompt text for the LLM.

ContextGraphManager.get_relevant_subgraph() returns a scored list of
GraphNode objects; the orchestrator also has the GraphEdge objects between
them (fetched alongside, or via export_graph_for_viz during debugging). This
module turns that (nodes, edges) pair into the Markdown block that gets
injected into the Planner/Retriever/Validator prompts in place of raw
conversation history.
"""

from typing import Dict, List

from app.graph.schema import EdgeType, GraphEdge, GraphNode, NodeType

_ENTITY_SUBTYPE_LABELS = {
    "bia_decision": "BIA Decision",
    "circuit_opinion": "Circuit Opinion",
    "uscis_policy": "USCIS Policy",
    "ina_statute": "INA Statute",
    "cfr_regulation": "CFR Regulation",
    "country_conditions": "Country Conditions",
}

# How an outgoing edge from an entity reads in the forward direction.
_FORWARD_EDGE_VERBS = {
    EdgeType.CITES: "cites",
    EdgeType.OVERTURNS: "overturns",
    EdgeType.CIRCUIT_SPLIT_WITH: "circuit_split_with",
    EdgeType.SUPERSEDED_BY: "superseded_by",
    EdgeType.ESTABLISHES_STANDARD: "establishes_standard",
    EdgeType.APPLIES_IN: "applies_in",
}

# How an *incoming* edge reads from the entity's point of view — only edge
# types with a natural passive-voice reading are shown in reverse, to avoid
# printing confusing duplicate lines for edges with no clean inverse.
_REVERSE_EDGE_VERBS = {
    EdgeType.CITES: "cited_by",
    EdgeType.OVERTURNS: "overturned_by",
    EdgeType.SUPERSEDED_BY: "supersedes",
}

_MAX_CHUNK_CHARS = 4000


class SubgraphSerializer:
    """Converts a (nodes, edges) subgraph into structured prompt text."""

    def serialize(self, nodes: List[GraphNode], edges: List[GraphEdge]) -> str:
        if not nodes:
            return (
                "## Current Context Graph\n\n"
                "(No prior context yet — this is the first turn of this research session.)\n"
            )

        nodes_by_id: Dict[str, GraphNode] = {n.id: n for n in nodes}
        outgoing: Dict[str, List[GraphEdge]] = {}
        incoming: Dict[str, List[GraphEdge]] = {}
        for edge in edges:
            outgoing.setdefault(edge.source_id, []).append(edge)
            incoming.setdefault(edge.target_id, []).append(edge)

        sections: List[str] = []

        entities = self._serialize_entities(nodes, nodes_by_id, outgoing, incoming)
        if entities:
            sections.append("### Legal Entities Discovered:\n" + entities)

        evidence = self._serialize_chunks(nodes)
        if evidence:
            sections.append("### Retrieved Evidence:\n" + evidence)

        reasoning = self._serialize_reasoning(nodes)
        if reasoning:
            sections.append("### Reasoning So Far:\n" + reasoning)

        circuit_info = self._serialize_circuit_splits(edges, nodes_by_id)
        if circuit_info:
            sections.append("### Circuit Information:\n" + circuit_info)

        body = "\n\n".join(sections) if sections else "(Subgraph contained no renderable nodes.)"

        return (
            "## Current Context Graph\n\n"
            f"{body}\n\n"
            "Use this retrieved context when formulating your response.\n"
        )

    # ------------------------------------------------------------------

    def _serialize_entities(
        self,
        nodes: List[GraphNode],
        nodes_by_id: Dict[str, GraphNode],
        outgoing: Dict[str, List[GraphEdge]],
        incoming: Dict[str, List[GraphEdge]],
    ) -> str:
        entities = sorted(
            (n for n in nodes if n.type == NodeType.ENTITY),
            key=lambda n: n.relevance_score,
            reverse=True,
        )
        if not entities:
            return ""

        lines: List[str] = []
        for entity in entities:
            subtype = str(entity.properties.get("subtype", ""))
            subtype_label = _ENTITY_SUBTYPE_LABELS.get(
                subtype, subtype.replace("_", " ").title() if subtype else "Legal Authority"
            )
            citation = entity.properties.get("citation")

            header = f"- [{subtype_label}] {entity.label}"
            if citation:
                header += f" ({citation})"
            lines.append(header)

            for edge in outgoing.get(entity.id, []):
                verb = _FORWARD_EDGE_VERBS.get(edge.type, edge.type.value)
                detail = (edge.properties or {}).get("detail")
                target = nodes_by_id.get(edge.target_id)
                if detail:
                    suffix = f": {detail}"
                elif target:
                    suffix = f": {target.label}"
                else:
                    suffix = ""
                lines.append(f"  → {verb}{suffix}")

            for edge in incoming.get(entity.id, []):
                verb = _REVERSE_EDGE_VERBS.get(edge.type)
                if verb is None:
                    continue
                source = nodes_by_id.get(edge.source_id)
                source_label = source.label if source else edge.source_id
                lines.append(f"  → {verb}: [{source_label}]")

        return "\n".join(lines)

    def _serialize_chunks(self, nodes: List[GraphNode]) -> str:
        chunks = sorted(
            (n for n in nodes if n.type == NodeType.CHUNK),
            key=lambda n: n.relevance_score,
            reverse=True,
        )
        if not chunks:
            return ""

        lines: List[str] = []
        for chunk in chunks:
            source = chunk.properties.get("source", "unknown source")
            text = chunk.properties.get("text", chunk.label) or ""
            if len(text) > _MAX_CHUNK_CHARS:
                text = text[:_MAX_CHUNK_CHARS].rstrip() + "…"
            lines.append(f'- [Chunk from {source}]: "{text}"')
            lines.append(f"  relevance: {chunk.relevance_score:.2f}")

        return "\n".join(lines)

    def _serialize_reasoning(self, nodes: List[GraphNode]) -> str:
        reasoning_nodes = sorted(
            (n for n in nodes if n.type == NodeType.REASONING),
            key=lambda n: n.properties.get("step", 0),
        )
        if not reasoning_nodes:
            return ""

        lines: List[str] = []
        for node in reasoning_nodes:
            step = node.properties.get("step", "?")
            action = node.properties.get("action", "")
            finding = node.properties.get("finding", "")
            if action and finding:
                text = f"{action}: {finding}"
            else:
                text = action or finding
            lines.append(f"{step}. {text}")

        return "\n".join(lines)

    def _serialize_circuit_splits(
        self, edges: List[GraphEdge], nodes_by_id: Dict[str, GraphNode]
    ) -> str:
        splits = [e for e in edges if e.type == EdgeType.CIRCUIT_SPLIT_WITH]
        if not splits:
            return ""

        lines: List[str] = []
        for edge in splits:
            source = nodes_by_id.get(edge.source_id)
            target = nodes_by_id.get(edge.target_id)
            source_label = source.label if source else edge.source_id
            target_label = target.label if target else edge.target_id
            issue = (edge.properties or {}).get("issue", "this issue")
            lines.append(f"- Circuit split detected: {source_label} vs {target_label} on {issue}")

        return "\n".join(lines)
