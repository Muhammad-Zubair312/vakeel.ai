"""All tool implementations the Retriever agent can call.

Tools are built per-request via build_tools(), not defined as bare
module-level @tool functions. Each nested tool function closes over the
*session-scoped* ContextGraphManager and the *shared* knowledge-base graph
+ vector index for this one request, so concurrent sessions across
different firms never share mutable state or leak into each other.

Vector search embeddings intentionally still use the same embedding model
Section 2's ingestion pipeline used (Google's text-embedding-004), NOT
DeepSeek — a query embedding has to live in the same vector space as the
corpus it's being compared against, and DeepSeek doesn't expose an
embeddings endpoint. This is a vector-space consistency requirement, not a
"reasoning LLM call" — it doesn't conflict with this section's DeepSeek-only
instruction for the Planner/Retriever/Validator's actual text generation.
"""

import logging
from typing import Any, Dict, List, Optional

from langchain_core.tools import BaseTool, tool

from app.graph.context_graph import ContextGraphManager
from app.graph.schema import EdgeType, GraphNode, NodeType

logger = logging.getLogger("vakeel.agents.tools")

_TOP_K = 8


def build_tools(
    *,
    context_graph: ContextGraphManager,
    kb_graph: ContextGraphManager,
    chroma_collection: Any,
    embeddings: Any,
) -> List[BaseTool]:
    """Construct the Retriever's tool set, bound to this request's session
    graph, the shared knowledge-base graph, and the vector index."""

    async def _vector_search(
        query: str, doc_type: Optional[str], top_k: int = _TOP_K, case_name: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        vector = await embeddings.aembed_query(query)
        
        where_clauses = []
        if doc_type:
            where_clauses.append({"doc_type": doc_type})
        if case_name:
            where_clauses.append({"title": case_name})
            
        where = None
        if len(where_clauses) > 1:
            where = {"$and": where_clauses}
        elif where_clauses:
            where = where_clauses[0]
            
        result = await chroma_collection.query(query_embeddings=[vector], n_results=top_k, where=where)

        hits: List[Dict[str, Any]] = []
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        for doc, meta, distance in zip(documents, metadatas, distances):
            meta = meta or {}
            relevance = max(0.0, 1.0 - distance)

            # ── Parent-child expansion (small-to-big retrieval) ────────────
            # The child chunk was embedded for precise vector search.
            # If the ingestion pipeline stored a richer parent paragraph in
            # metadata, send that to the LLM instead — it contains the full
            # legal holding, not just a sentence fragment.
            parent_text = meta.get("parent_text")
            context_text = parent_text if parent_text else doc

            hits.append({"text": context_text, "metadata": meta, "relevance": relevance})
        return hits

    @tool
    async def search_bia_decisions(
        query: str, 
        visa_category: Optional[str] = None,
        case_name: Optional[str] = None
    ) -> List[dict]:
        """Search BIA precedent decisions. Returns the top 5 most relevant chunks."""
        search_query = f"{query} {visa_category}" if visa_category else query
        
        # LLMs might prefix "Matter of" to the case_name, but our metadata title usually doesn't have it.
        clean_name = None
        if case_name:
            clean_name = case_name.replace("Matter of", "").strip()
            
        return await _vector_search(search_query, doc_type="bia_decision", case_name=clean_name)

    @tool
    async def search_circuit_opinions(
        query: str, circuit: Optional[str] = None, date_after: Optional[str] = None
    ) -> List[dict]:
        """Search federal circuit court immigration opinions."""
        hits = await _vector_search(query, doc_type="circuit_opinion")
        if circuit:
            filtered = [h for h in hits if circuit.lower() in str(h["metadata"].get("court", "")).lower()]
            hits = filtered or hits
        if date_after:
            filtered = [h for h in hits if str(h["metadata"].get("date", "")) >= date_after]
            hits = filtered or hits
        return hits

    @tool
    async def get_uscis_policy(topic: str, form_number: Optional[str] = None) -> dict:
        """Get the current USCIS policy memo or manual section on a topic."""
        search_query = f"{topic} {form_number}" if form_number else topic
        hits = await _vector_search(search_query, doc_type="uscis_policy", top_k=1)
        if not hits:
            return {"found": False, "topic": topic}
        return {"found": True, **hits[0]}

    @tool
    async def get_ina_section(section: str) -> dict:
        """Get INA statute section text."""
        hits = await _vector_search(f"INA section {section}", doc_type="ina_statute", top_k=1)
        if not hits:
            return {"found": False, "section": section}
        return {"found": True, **hits[0]}

    @tool
    async def check_bia_precedential(decision_name: str) -> dict:
        """Check if a named BIA decision is still valid precedent (not vacated/superseded)."""
        entity_id = await kb_graph.find_node_by_property(NodeType.ENTITY, "name", decision_name)
        if entity_id is None:
            return {
                "valid": None,
                "superseded_by": None,
                "vacated": None,
                "note": "decision not found in knowledge base",
            }

        outgoing = await kb_graph.get_edges_for_node(entity_id, direction="outgoing")
        incoming = await kb_graph.get_edges_for_node(entity_id, direction="incoming")

        superseded_edge = next((e for e in outgoing if e.type == EdgeType.SUPERSEDED_BY), None)
        superseded_by_name = None
        if superseded_edge:
            target_node = await kb_graph.get_node(superseded_edge.target_id)
            superseded_by_name = target_node.label if target_node else superseded_edge.target_id

        # "Vacated" means some other decision points AT this one via OVERTURNS.
        vacated = any(e.type == EdgeType.OVERTURNS for e in incoming)

        return {"valid": not vacated and superseded_by_name is None, "superseded_by": superseded_by_name, "vacated": vacated}

    @tool
    async def detect_circuit_split(legal_issue: str) -> dict:
        """Check if a legal issue has different outcomes in different circuits."""
        split_edges = await kb_graph.get_edges_by_type(EdgeType.CIRCUIT_SPLIT_WITH)
        if not split_edges:
            return {"split_exists": False, "circuits": {}, "key_cases": []}

        issue_terms = set(legal_issue.lower().split())

        def _matches(edge) -> bool:
            text = str((edge.properties or {}).get("detail", "")).lower()
            return bool(issue_terms & set(text.split()))

        relevant = [e for e in split_edges if _matches(e)] or split_edges[:1]
        edge = relevant[0]

        source_node = await kb_graph.get_node(edge.source_id)
        target_node = await kb_graph.get_node(edge.target_id)

        return {
            "split_exists": True,
            "circuits": {
                "broad": source_node.label if source_node else edge.source_id,
                "narrow": target_node.label if target_node else edge.target_id,
            },
            "key_cases": [source_node.label if source_node else "", target_node.label if target_node else ""],
            "detail": (edge.properties or {}).get("detail"),
        }

    @tool
    async def get_country_conditions(country: str) -> dict:
        """Get State Dept country conditions report (for asylum cases)."""
        hits = await _vector_search(f"country conditions {country}", doc_type="country_conditions", top_k=1)
        if not hits:
            return {
                "found": False,
                "country": country,
                "note": (
                    "Country conditions ingestion isn't wired into the pipeline yet — "
                    "no State Department reports are indexed."
                ),
            }
        return {"found": True, **hits[0]}

    @tool
    async def update_context_graph(nodes: List[dict], edges: List[dict]) -> dict:
        """Update the session's live context graph with new nodes and edges."""
        created_node_ids: Dict[str, str] = {}

        for node in nodes:
            try:
                node_type = NodeType(node["type"])
            except (KeyError, ValueError):
                logger.warning("tools.update_context_graph.unknown_node_type", extra={"node": node})
                continue

            if node_type == NodeType.ENTITY:
                graph_node = GraphNode(
                    id="",
                    type=NodeType.ENTITY,
                    label=node["label"],
                    properties=node.get("properties", {}),
                    relevance_score=node.get("relevance_score", 1.0),
                )
                node_id = await context_graph.add_entity(graph_node)
            elif node_type == NodeType.CHUNK:
                node_id = await context_graph.add_chunk(
                    node["label"],
                    source=node.get("properties", {}).get("source", ""),
                    relevance=node.get("relevance_score", 1.0),
                )
            else:
                continue

            created_node_ids[node.get("ref", node["label"])] = node_id

        edges_created = 0
        for edge in edges:
            source_id = created_node_ids.get(edge["source"], edge["source"])
            target_id = created_node_ids.get(edge["target"], edge["target"])
            try:
                edge_type = EdgeType(edge["type"])
            except (KeyError, ValueError):
                continue

            await context_graph.add_edge(source_id, target_id, edge_type, **edge.get("properties", {}))
            edges_created += 1

        return {"nodes_created": len(created_node_ids), "edges_created": edges_created}

    return [
        search_bia_decisions,
        search_circuit_opinions,
        get_uscis_policy,
        get_ina_section,
        check_bia_precedential,
        detect_circuit_split,
        get_country_conditions,
        update_context_graph,
    ]
