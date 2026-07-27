"""ContextGraphManager — the live, per-session working-memory graph in Neo4j.

Every node label is namespaced with the firm + session so that a single
Neo4j database can safely host many tenants: two firms' sessions never share
a label, so a query scoped to `EntityNode_firm_x_session_y` structurally
cannot return another tenant's nodes, even if a query parameter were ever
malformed. Relationship types and label names cannot be parameterized in
Cypher, so the namespace is sanitized to `[A-Za-z0-9_]` before being
interpolated into query strings, and every dynamic identifier is additionally
backtick-quoted.
"""

import asyncio
import json
import logging
import math
import re
import time
import uuid
from typing import Any, Dict, List, Optional

from neo4j import AsyncDriver

from app.graph.schema import EdgeType, GraphEdge, GraphNode, NodeType

logger = logging.getLogger("vakeel.graph")

_UNSAFE_CHARS = re.compile(r"[^A-Za-z0-9_]")

# How quickly a node's contribution to relevance decays with age. 1 hour
# half-life means evidence found 3 turns ago still matters, but stuff from
# hours earlier in a long session is naturally deprioritized.
_RECENCY_HALF_LIFE_SECONDS = 3600.0

# Node types whose relevance_score makes them candidates for pruning. The
# QueryNode and ToolCallNode are structural/audit nodes and are never pruned.
_PRUNABLE_TYPES = (NodeType.ENTITY, NodeType.CHUNK, NodeType.REASONING)


def _sanitize(value: str) -> str:
    """Make a string safe to interpolate into a Cypher label/index name."""
    return _UNSAFE_CHARS.sub("_", value)


class ContextGraphManager:
    """Per-(firm, session) manager for the live Context Graph."""

    def __init__(self, driver: AsyncDriver, firm_id: str, session_id: str):
        self.driver = driver
        self.firm_id = firm_id
        self.session_id = session_id
        self.namespace = f"firm_{_sanitize(firm_id)}_session_{_sanitize(session_id)}"

        self._labels: Dict[NodeType, str] = {
            node_type: f"{node_type.value}_{self.namespace}" for node_type in NodeType
        }
        self._indexes_ready = False
        self._current_query_id: Optional[str] = None

    # ------------------------------------------------------------------
    # Low-level query execution helpers
    # ------------------------------------------------------------------

    async def _write(self, query: str, params: Dict[str, Any]) -> List[dict]:
        async def _tx(tx):
            result = await tx.run(query, params)
            return [record.data() async for record in result]

        async with self.driver.session() as session:
            return await session.execute_write(_tx)

    async def _read(self, query: str, params: Dict[str, Any]) -> List[dict]:
        async def _tx(tx):
            result = await tx.run(query, params)
            return [record.data() async for record in result]

        async with self.driver.session() as session:
            return await session.execute_read(_tx)

    async def _schema_stmt(self, query: str) -> None:
        # CREATE INDEX / DROP INDEX are schema operations and must run as
        # their own auto-commit statement — they cannot share a transaction
        # with a data read/write.
        async with self.driver.session() as session:
            result = await session.run(query)
            await result.consume()

    async def _ensure_indexes(self) -> None:
        if self._indexes_ready:
            return

        # Every session's labels are freshly namespaced (see this class's
        # docstring), so these are never no-ops against an already-indexed
        # label — each one genuinely creates a new index, every session.
        # They're independent DDL statements on different labels/properties,
        # so running the 7 round trips concurrently instead of one-at-a-time
        # turns this into the cost of the slowest one instead of their sum.
        statements = [
            f"CREATE INDEX `idx_{label}_id` IF NOT EXISTS FOR (n:`{label}`) ON (n.id)"
            for label in self._labels.values()
        ]
        entity_label = self._labels[NodeType.ENTITY]
        statements.append(
            f"CREATE INDEX `idx_{entity_label}_name` IF NOT EXISTS FOR (n:`{entity_label}`) ON (n.name)"
        )
        statements.append(
            f"CREATE INDEX `idx_{entity_label}_source_id` IF NOT EXISTS FOR (n:`{entity_label}`) ON (n.source_id)"
        )

        await asyncio.gather(*(self._schema_stmt(stmt) for stmt in statements))

        self._indexes_ready = True

    def _label(self, node_type: NodeType) -> str:
        return self._labels[node_type]

    # ------------------------------------------------------------------
    # Node construction
    # ------------------------------------------------------------------

    async def initialize_session(self, query_text: str) -> str:
        """Create a QueryNode for this research turn. Returns the query_node_id."""
        await self._ensure_indexes()

        node_id = str(uuid.uuid4())
        label = self._label(NodeType.QUERY)
        query = f"""
        CREATE (q:`{label}` {{
            id: $id, text: $text, type: $type,
            relevance_score: 1.0, timestamp: $timestamp
        }})
        RETURN q.id AS id
        """
        await self._write(
            query,
            {"id": node_id, "text": query_text, "type": NodeType.QUERY.value, "timestamp": time.time()},
        )

        self._current_query_id = node_id
        return node_id

    async def add_entity(self, entity: GraphNode) -> str:
        """Add/deduplicate an entity node (BIA decision, statute, etc.).

        Deduplicated by (name, subtype) via MERGE — re-discovering the same
        authority in a later turn bumps its relevance rather than creating a
        duplicate node.
        """
        await self._ensure_indexes()

        label = self._label(NodeType.ENTITY)
        node_id = entity.id or str(uuid.uuid4())
        subtype = str((entity.properties or {}).get("subtype", ""))
        embedding = (entity.properties or {}).get("embedding")
        # Promoted to a top-level property (in addition to living inside
        # properties_json) so callers can look entities up by it via
        # find_node_by_property — e.g. the ingestion pipeline's
        # already-ingested-this-document check keyed on a stable external id.
        source_id = (entity.properties or {}).get("source_id")
        timestamp = entity.timestamp or time.time()

        query = f"""
        MERGE (e:`{label}` {{name: $name, subtype: $subtype}})
        ON CREATE SET
            e.id = $id,
            e.type = $type,
            e.properties_json = $properties_json,
            e.embedding = $embedding,
            e.source_id = $source_id,
            e.relevance_score = $relevance_score,
            e.timestamp = $timestamp
        ON MATCH SET
            e.relevance_score = CASE
                WHEN $relevance_score > e.relevance_score THEN $relevance_score
                ELSE e.relevance_score
            END,
            e.timestamp = $timestamp
        RETURN e.id AS id
        """
        records = await self._write(
            query,
            {
                "name": entity.label,
                "subtype": subtype,
                "id": node_id,
                "type": NodeType.ENTITY.value,
                "properties_json": json.dumps(entity.properties or {}, default=str),
                "embedding": embedding,
                "source_id": source_id,
                "relevance_score": entity.relevance_score,
                "timestamp": timestamp,
            },
        )
        return records[0]["id"]

    async def add_chunk(self, chunk_text: str, source: str, relevance: float) -> str:
        """Add a retrieved chunk node, linking to the current query and, if a
        matching entity name is already known, to its parent entity."""
        await self._ensure_indexes()

        node_id = str(uuid.uuid4())
        label = self._label(NodeType.CHUNK)
        query = f"""
        CREATE (c:`{label}` {{
            id: $id, text: $text, source: $source, type: $type,
            relevance_score: $relevance_score, timestamp: $timestamp
        }})
        RETURN c.id AS id
        """
        await self._write(
            query,
            {
                "id": node_id,
                "text": chunk_text,
                "source": source,
                "type": NodeType.CHUNK.value,
                "relevance_score": relevance,
                "timestamp": time.time(),
            },
        )

        if self._current_query_id:
            await self.add_edge(node_id, self._current_query_id, EdgeType.RETRIEVED_FOR)

        entity_label = self._label(NodeType.ENTITY)
        matches = await self._read(
            f"MATCH (e:`{entity_label}` {{name: $source}}) RETURN e.id AS id LIMIT 1",
            {"source": source},
        )
        if matches:
            await self.add_edge(node_id, matches[0]["id"], EdgeType.SUPPORTS)

        return node_id

    async def add_reasoning_step(
        self, step: int, action: str, finding: str, confidence: float
    ) -> str:
        """Add a reasoning node recording one step of the agent's chain of thought."""
        await self._ensure_indexes()

        node_id = str(uuid.uuid4())
        label = self._label(NodeType.REASONING)
        query = f"""
        CREATE (r:`{label}` {{
            id: $id, step: $step, action: $action, finding: $finding, type: $type,
            confidence: $confidence, relevance_score: $confidence, timestamp: $timestamp
        }})
        RETURN r.id AS id
        """
        await self._write(
            query,
            {
                "id": node_id,
                "step": step,
                "action": action,
                "finding": finding,
                "confidence": confidence,
                "type": NodeType.REASONING.value,
                "timestamp": time.time(),
            },
        )

        if self._current_query_id:
            # Base structural link so the step stays part of the traversable
            # session subgraph. Call add_edge() separately to record which
            # specific chunk/entity nodes this step drew on, once known.
            await self.add_edge(node_id, self._current_query_id, EdgeType.REASONED_FROM)

        return node_id

    async def add_tool_call(self, tool_name: str, args: dict, result: Any) -> str:
        """Add a tool-call node capturing the invocation and its result."""
        await self._ensure_indexes()

        node_id = str(uuid.uuid4())
        label = self._label(NodeType.TOOL_CALL)
        query = f"""
        CREATE (t:`{label}` {{
            id: $id, tool_name: $tool_name, args_json: $args_json,
            result_json: $result_json, type: $type,
            relevance_score: 1.0, timestamp: $timestamp
        }})
        RETURN t.id AS id
        """
        await self._write(
            query,
            {
                "id": node_id,
                "tool_name": tool_name,
                "args_json": json.dumps(args, default=str),
                "result_json": json.dumps(result, default=str),
                "type": NodeType.TOOL_CALL.value,
                "timestamp": time.time(),
            },
        )

        if self._current_query_id:
            await self.add_edge(self._current_query_id, node_id, EdgeType.TOOL_USED)

        return node_id

    async def add_edge(
        self, source_id: str, target_id: str, edge_type: EdgeType, **props: Any
    ) -> None:
        """Add a typed edge between two existing nodes (matched by id)."""
        weight = float(props.pop("weight", 1.0))
        query = f"""
        MATCH (a {{id: $source_id}}), (b {{id: $target_id}})
        MERGE (a)-[r:`{edge_type.value}`]->(b)
        SET r += $props, r.weight = $weight
        """
        await self._write(
            query,
            {"source_id": source_id, "target_id": target_id, "props": props, "weight": weight},
        )

    async def find_node_by_property(
        self, node_type: NodeType, property_name: str, value: Any
    ) -> Optional[str]:
        """Look up a node of the given type by an arbitrary property (e.g. an
        ingested document's stable external source_id). Used for idempotency
        checks; safe against injection because `property_name` is passed as a
        genuine Cypher query parameter via dynamic subscript access
        (`n[$property_name]`), not string-interpolated.
        """
        label = self._label(node_type)
        records = await self._read(
            f"MATCH (n:`{label}`) WHERE n[$property_name] = $value RETURN n.id AS id LIMIT 1",
            {"property_name": property_name, "value": value},
        )
        return records[0]["id"] if records else None

    async def get_node(self, node_id: str) -> Optional[GraphNode]:
        """Fetch a single node by id, regardless of its type label. IDs are
        UUIDs, so no label needs to be known upfront (mirrors how add_edge
        already matches nodes purely by id)."""
        records = await self._read("MATCH (n {id: $node_id}) RETURN n LIMIT 1", {"node_id": node_id})
        if not records:
            return None
        return self._to_graph_node(records[0]["n"])

    async def get_edges_for_node(
        self,
        node_id: str,
        edge_type: Optional[EdgeType] = None,
        direction: str = "any",
    ) -> List[GraphEdge]:
        """Fetch edges touching one node, optionally filtered by type/
        direction. Prefer this over export_graph_for_viz() (an O(entire
        namespace) scan) whenever the question is about one specific node —
        e.g. "has this decision been overturned?"."""
        if direction not in {"any", "outgoing", "incoming"}:
            raise ValueError(f"Unsupported direction: {direction!r}")

        params: Dict[str, Any] = {"node_id": node_id}
        type_clause = ""
        if edge_type is not None:
            type_clause = "AND type(r) = $edge_type"
            params["edge_type"] = edge_type.value

        edges: List[GraphEdge] = []

        if direction in ("any", "outgoing"):
            records = await self._read(
                f"""
                MATCH (a {{id: $node_id}})-[r]->(b)
                WHERE true {type_clause}
                RETURN a.id AS source, b.id AS target, type(r) AS rel_type,
                       coalesce(r.weight, 1.0) AS weight, properties(r) AS props
                """,
                params,
            )
            edges.extend(self._records_to_edges(records))

        if direction in ("any", "incoming"):
            records = await self._read(
                f"""
                MATCH (a)-[r]->(b {{id: $node_id}})
                WHERE true {type_clause}
                RETURN a.id AS source, b.id AS target, type(r) AS rel_type,
                       coalesce(r.weight, 1.0) AS weight, properties(r) AS props
                """,
                params,
            )
            edges.extend(self._records_to_edges(records))

        return edges

    async def get_edges_by_type(self, edge_type: EdgeType) -> List[GraphEdge]:
        """Fetch every edge of a given type within this namespace — e.g. every
        known CIRCUIT_SPLIT_WITH pair — for cross-cutting queries that aren't
        anchored to one starting node. Relationship-type is an efficient
        Cypher traversal filter, so this is far cheaper than scanning every
        node label the way export_graph_for_viz() does."""
        label_filter = " OR ".join(f"a:`{label}`" for label in self._labels.values())
        records = await self._read(
            f"""
            MATCH (a)-[r:`{edge_type.value}`]->(b)
            WHERE {label_filter}
            RETURN a.id AS source, b.id AS target, type(r) AS rel_type,
                   coalesce(r.weight, 1.0) AS weight, properties(r) AS props
            """,
            {},
        )
        return self._records_to_edges(records)

    @staticmethod
    def _records_to_edges(records: List[dict]) -> List[GraphEdge]:
        edges: List[GraphEdge] = []
        for record in records:
            try:
                edge_type = EdgeType(record["rel_type"])
            except ValueError:
                continue
            props = {k: v for k, v in (record.get("props") or {}).items() if k != "weight"}
            edges.append(
                GraphEdge(
                    source_id=record["source"],
                    target_id=record["target"],
                    type=edge_type,
                    weight=record["weight"],
                    properties=props,
                )
            )
        return edges

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------

    async def get_relevant_subgraph(
        self, query_embedding: List[float], max_nodes: int = 20
    ) -> List[GraphNode]:
        """Traverse the graph and return the most relevant subgraph for the
        next LLM call.

        Algorithm:
        1. Start from the session's current QueryNode.
        2. Walk up to depth 3, undirected (edges are stored with the
           direction that reads naturally — e.g. chunk -> entity — so an
           undirected walk is required to reach everything within 3 hops
           regardless of which way an individual edge points).
        3. Score each node: relevance_score * recency_weight * (1 +
           connection_count) * embedding_similarity. Only EntityNode carries
           a stored embedding today (chunks' vectors live in ChromaDB, not
           Neo4j); nodes without one get a neutral 1.0 similarity factor.
        4. Return the top `max_nodes` nodes by score.
        """
        if not self._current_query_id:
            return []

        query_label = self._label(NodeType.QUERY)
        cypher = f"""
        MATCH (q:`{query_label}` {{id: $query_id}})
        MATCH (q)-[*1..3]-(n)
        WHERE n.id <> $query_id
        WITH DISTINCT n
        OPTIONAL MATCH (n)-[rel]-()
        RETURN n, count(rel) AS connection_count
        """
        records = await self._read(cypher, {"query_id": self._current_query_id})

        now = time.time()
        scored: List[tuple] = []
        for record in records:
            raw_node = record["n"]
            connection_count = record.get("connection_count") or 0
            node = self._to_graph_node(raw_node)

            elapsed = max(now - node.timestamp, 0.0)
            recency_weight = math.exp(-elapsed / _RECENCY_HALF_LIFE_SECONDS)

            embedding = raw_node.get("embedding")
            similarity = self._cosine_similarity(query_embedding, embedding)

            score = node.relevance_score * recency_weight * (1 + connection_count) * similarity
            scored.append((score, node))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [node for _, node in scored[:max_nodes]]

    @staticmethod
    def _cosine_similarity(a: Optional[List[float]], b: Optional[List[float]]) -> float:
        """Cosine similarity, clamped to a small positive floor so a node
        never gets fully zeroed out just for lacking an embedding."""
        if a is None or b is None or len(a) == 0 or len(b) == 0 or len(a) != len(b):
            return 1.0

        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))
        if norm_a == 0 or norm_b == 0:
            return 1.0

        return max(dot / (norm_a * norm_b), 0.05)

    def _to_graph_node(self, raw_node: Any) -> GraphNode:
        data = dict(raw_node)

        try:
            node_type = NodeType(data.get("type"))
        except ValueError:
            node_type = NodeType.ENTITY

        properties_json = data.get("properties_json")
        if properties_json:
            try:
                properties = json.loads(properties_json)
            except (TypeError, ValueError):
                properties = {}
        else:
            excluded = {"id", "type", "timestamp", "relevance_score", "name", "properties_json"}
            properties = {k: v for k, v in data.items() if k not in excluded}

        label = (
            data.get("name")
            or data.get("text")
            or data.get("action")
            or data.get("tool_name")
            or data.get("id")
        )

        return GraphNode(
            id=data["id"],
            type=node_type,
            label=label,
            properties=properties,
            relevance_score=float(data.get("relevance_score", 1.0)),
            timestamp=float(data.get("timestamp", 0.0)),
        )

    # ------------------------------------------------------------------
    # Lifecycle / maintenance
    # ------------------------------------------------------------------

    async def prune_stale_nodes(self, min_relevance: float = 0.3) -> int:
        """Remove low-relevance Entity/Chunk/Reasoning nodes. Returns count removed."""
        total_removed = 0

        for node_type in _PRUNABLE_TYPES:
            label = self._label(node_type)

            count_records = await self._read(
                f"MATCH (n:`{label}`) WHERE n.relevance_score < $min_relevance RETURN count(n) AS cnt",
                {"min_relevance": min_relevance},
            )
            count = count_records[0]["cnt"] if count_records else 0

            if count:
                await self._write(
                    f"MATCH (n:`{label}`) WHERE n.relevance_score < $min_relevance DETACH DELETE n",
                    {"min_relevance": min_relevance},
                )
                total_removed += count

        if total_removed:
            logger.info(
                "vakeel.graph.pruned",
                extra={"namespace": self.namespace, "removed": total_removed, "min_relevance": min_relevance},
            )

        return total_removed

    async def get_node_count(self) -> int:
        """Return the current total node count across all types (for budget checks)."""
        total = 0
        for label in self._labels.values():
            records = await self._read(f"MATCH (n:`{label}`) RETURN count(n) AS cnt", {})
            total += records[0]["cnt"] if records else 0
        return total

    async def list_nodes(
        self,
        node_type: NodeType,
        limit: int = 200,
        order_by: str = "timestamp",
        descending: bool = True,
    ) -> List[GraphNode]:
        """List nodes of a given type, most-recent first by default.

        Used e.g. by the ingestion pipeline to sample already-known entities
        to compare a newly ingested document against for relationship
        detection. `order_by` is restricted to a fixed whitelist and
        interpolated directly (Cypher can't parameterize property names in
        ORDER BY), so it is never taken from unsanitized user input.
        """
        if order_by not in {"timestamp", "relevance_score", "name"}:
            raise ValueError(f"Unsupported order_by: {order_by!r}")

        label = self._label(node_type)
        direction = "DESC" if descending else "ASC"
        records = await self._read(
            f"MATCH (n:`{label}`) RETURN n ORDER BY n.{order_by} {direction} LIMIT $limit",
            {"limit": limit},
        )
        return [self._to_graph_node(record["n"]) for record in records]

    async def clear_session(self) -> None:
        """Delete all nodes/indexes in this session namespace (called on session end)."""
        for label in self._labels.values():
            await self._write(f"MATCH (n:`{label}`) DETACH DELETE n", {})

        for label in self._labels.values():
            await self._schema_stmt(f"DROP INDEX `idx_{label}_id` IF EXISTS")

        entity_label = self._labels[NodeType.ENTITY]
        await self._schema_stmt(f"DROP INDEX `idx_{entity_label}_name` IF EXISTS")
        await self._schema_stmt(f"DROP INDEX `idx_{entity_label}_source_id` IF EXISTS")

        self._indexes_ready = False
        self._current_query_id = None
        logger.info("vakeel.graph.session_cleared", extra={"namespace": self.namespace})

    async def export_graph_for_viz(self) -> dict:
        """Return {nodes: [...], edges: [...]} for the frontend D3 visualization."""
        nodes: List[dict] = []
        for label in self._labels.values():
            records = await self._read(f"MATCH (n:`{label}`) RETURN n", {})
            for record in records:
                node = self._to_graph_node(record["n"])
                nodes.append(
                    {
                        "id": node.id,
                        "type": node.type.value,
                        "label": node.label,
                        "properties": node.properties,
                        "relevance_score": node.relevance_score,
                        "timestamp": node.timestamp,
                    }
                )

        label_filter = " OR ".join(f"a:`{label}`" for label in self._labels.values())
        edge_records = await self._read(
            f"""
            MATCH (a)-[r]->(b)
            WHERE {label_filter}
            RETURN a.id AS source, b.id AS target, type(r) AS rel_type,
                   coalesce(r.weight, 1.0) AS weight, properties(r) AS props
            """,
            {},
        )
        edges = [
            {
                "source": record["source"],
                "target": record["target"],
                "type": record["rel_type"],
                "weight": record["weight"],
                "properties": {k: v for k, v in (record["props"] or {}).items() if k != "weight"},
            }
            for record in edge_records
        ]

        return {"nodes": nodes, "edges": edges}
