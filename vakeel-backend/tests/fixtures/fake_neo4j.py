"""A small in-memory Cypher-pattern interpreter standing in for Neo4j in
tests. Not a general Cypher engine — it pattern-matches the fixed, known set
of query strings app/graph/context_graph.py generates and applies them to a
plain adjacency-list graph. Originated as a scratch dry-run harness across
Sections 2-5; promoted here because it's genuinely reusable test
infrastructure, not because it's a substitute for testing against a real
Neo4j instance (see tests/integration/ for what still needs one, if any).
"""

import re
from typing import Any, Dict, List, Optional


def _backtick_after(query: str, marker: str) -> Optional[str]:
    idx = query.find(marker)
    if idx == -1:
        return None
    match = re.search(r"`([^`]+)`", query[idx:])
    return match.group(1) if match else None


def _all_backticks_after(query: str, marker: str) -> set:
    idx = query.find(marker)
    if idx == -1:
        return set()
    return set(re.findall(r"`([^`]+)`", query[idx:]))


class FakeGraphStore:
    def __init__(self) -> None:
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.node_label: Dict[str, str] = {}
        self.entity_merge_key: Dict[tuple, str] = {}
        self.edges: List[Dict[str, Any]] = []
        self.adj: Dict[str, List[tuple]] = {}
        self.query_log: List[str] = []

    def add_node(self, node_id: str, label: str, props: Dict[str, Any]) -> None:
        self.nodes[node_id] = props
        self.node_label[node_id] = label

    def add_edge(self, source_id: str, target_id: str, edge_type: str, weight: float, props: Dict[str, Any]) -> None:
        self.edges.append({"source": source_id, "target": target_id, "type": edge_type, "weight": weight, **props})
        self.adj.setdefault(source_id, []).append((edge_type, target_id))
        self.adj.setdefault(target_id, []).append((edge_type, source_id))

    def nodes_for_label(self, label: str) -> List[Dict[str, Any]]:
        return [n for nid, n in self.nodes.items() if self.node_label.get(nid) == label]

    def bfs_undirected(self, start_id: str, max_depth: int = 3) -> set:
        visited = {start_id}
        frontier = {start_id}
        result: set = set()
        for _ in range(max_depth):
            next_frontier = set()
            for node_id in frontier:
                for _edge_type, other_id in self.adj.get(node_id, []):
                    if other_id not in visited:
                        visited.add(other_id)
                        next_frontier.add(other_id)
                        result.add(other_id)
            frontier = next_frontier
            if not frontier:
                break
        return result


def _edge_row(e: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "source": e["source"],
        "target": e["target"],
        "rel_type": e["type"],
        "weight": e["weight"],
        "props": {k: v for k, v in e.items() if k not in ("source", "target", "type", "weight")},
    }


class FakeResult:
    def __init__(self, records: List[Dict[str, Any]]) -> None:
        self._records = records

    def __aiter__(self):
        return self._agen()

    async def _agen(self):
        for r in self._records:
            yield _FakeRecord(r)

    async def consume(self) -> None:
        return None


class _FakeRecord(dict):
    def data(self) -> Dict[str, Any]:
        return dict(self)


class FakeTx:
    def __init__(self, store: FakeGraphStore) -> None:
        self.store = store

    async def run(self, query: str, params: Optional[Dict[str, Any]] = None) -> FakeResult:
        params = params or {}
        store = self.store
        store.query_log.append(query.strip().splitlines()[0])
        stripped = query.strip()

        if "CREATE INDEX" in query or "DROP INDEX" in query:
            return FakeResult([])

        # --- writes ---

        if "MERGE (e:`" in query and "ON CREATE SET" in query:
            label = _backtick_after(query, "MERGE (e:")
            key = (label, params["name"], params["subtype"])
            if key in store.entity_merge_key:
                node_id = store.entity_merge_key[key]
                node = store.nodes[node_id]
                if params["relevance_score"] > node.get("relevance_score", 0):
                    node["relevance_score"] = params["relevance_score"]
                node["timestamp"] = params["timestamp"]
            else:
                node_id = params["id"]
                store.add_node(node_id, label, {
                    "id": node_id, "name": params["name"], "subtype": params["subtype"], "type": params["type"],
                    "properties_json": params["properties_json"], "embedding": params.get("embedding"),
                    "source_id": params.get("source_id"), "relevance_score": params["relevance_score"],
                    "timestamp": params["timestamp"],
                })
                store.entity_merge_key[key] = node_id
            return FakeResult([{"id": node_id}])

        if "CREATE (q:`" in query:
            label = _backtick_after(query, "CREATE (q:")
            store.add_node(params["id"], label, {
                "id": params["id"], "text": params["text"], "type": params["type"],
                "relevance_score": 1.0, "timestamp": params["timestamp"],
            })
            return FakeResult([{"id": params["id"]}])

        if "CREATE (c:`" in query:
            label = _backtick_after(query, "CREATE (c:")
            store.add_node(params["id"], label, {
                "id": params["id"], "text": params["text"], "source": params["source"], "type": params["type"],
                "relevance_score": params["relevance_score"], "timestamp": params["timestamp"],
            })
            return FakeResult([{"id": params["id"]}])

        if "CREATE (r:`" in query:
            label = _backtick_after(query, "CREATE (r:")
            store.add_node(params["id"], label, {
                "id": params["id"], "step": params["step"], "action": params["action"], "finding": params["finding"],
                "confidence": params["confidence"], "type": params["type"],
                "relevance_score": params["confidence"], "timestamp": params["timestamp"],
            })
            return FakeResult([{"id": params["id"]}])

        if "CREATE (t:`" in query:
            label = _backtick_after(query, "CREATE (t:")
            store.add_node(params["id"], label, {
                "id": params["id"], "tool_name": params["tool_name"], "args_json": params["args_json"],
                "result_json": params["result_json"], "type": params["type"],
                "relevance_score": 1.0, "timestamp": params["timestamp"],
            })
            return FakeResult([{"id": params["id"]}])

        if "MERGE (a)-[r:`" in query:
            edge_type = _backtick_after(query, "-[r:")
            store.add_edge(params["source_id"], params["target_id"], edge_type, params["weight"], params["props"])
            return FakeResult([])

        # --- reads ---

        if "{name: $source}" in query:
            label = _backtick_after(query, "MATCH (e:")
            found = next(
                (nid for nid, n in store.nodes.items()
                 if store.node_label.get(nid) == label and n.get("name") == params.get("source")),
                None,
            )
            return FakeResult([{"id": found}] if found else [])

        if "n[$property_name]" in query:
            label = _backtick_after(query, "MATCH (n:")
            found = next(
                (nid for nid, n in store.nodes.items()
                 if store.node_label.get(nid) == label and n.get(params["property_name"]) == params["value"]),
                None,
            )
            return FakeResult([{"id": found}] if found else [])

        if "MATCH (n {id: $node_id}) RETURN n" in query:
            node = store.nodes.get(params["node_id"])
            return FakeResult([{"n": node}] if node else [])

        if "MATCH (a {id: $node_id})-[r]->(b)" in query:
            rows = [
                _edge_row(e) for e in store.edges
                if e["source"] == params["node_id"] and (params.get("edge_type") is None or e["type"] == params["edge_type"])
            ]
            return FakeResult(rows)

        if "MATCH (a)-[r]->(b {id: $node_id})" in query:
            rows = [
                _edge_row(e) for e in store.edges
                if e["target"] == params["node_id"] and (params.get("edge_type") is None or e["type"] == params["edge_type"])
            ]
            return FakeResult(rows)

        if "[*1..3]-(n)" in query:
            visited_ids = store.bfs_undirected(params["query_id"], max_depth=3)
            rows = []
            for node_id in visited_ids:
                node = store.nodes.get(node_id)
                if node is None:
                    continue
                rows.append({"n": node, "connection_count": len(store.adj.get(node_id, []))})
            return FakeResult(rows)

        if "MATCH (a)-[r:`" in query and "WHERE a:" in query:
            edge_type = _backtick_after(query, "-[r:")
            allowed_labels = _all_backticks_after(query, "WHERE")
            rows = [
                _edge_row(e) for e in store.edges
                if e["type"] == edge_type and store.node_label.get(e["source"]) in allowed_labels
            ]
            return FakeResult(rows)

        if re.search(r"MATCH \(a\)-\[r\]->\(b\)\s*\n?\s*WHERE", query):
            allowed_labels = _all_backticks_after(query, "WHERE")
            rows = [_edge_row(e) for e in store.edges if store.node_label.get(e["source"]) in allowed_labels]
            return FakeResult(rows)

        if "ORDER BY n." in stripped:
            label = _backtick_after(query, "MATCH (n:")
            order_match = re.search(r"ORDER BY n\.(\w+) (DESC|ASC)", query)
            order_by, direction = order_match.group(1), order_match.group(2)
            nodes = sorted(store.nodes_for_label(label), key=lambda n: n.get(order_by, 0), reverse=direction == "DESC")
            return FakeResult([{"n": n} for n in nodes[: params.get("limit", len(nodes))]])

        if re.match(r"MATCH \(n:`[^`]+`\)\s+RETURN n\s*$", stripped):
            label = _backtick_after(query, "MATCH (n:")
            return FakeResult([{"n": n} for n in store.nodes_for_label(label)])

        if "RETURN count(n) AS cnt" in query:
            label = _backtick_after(query, "MATCH (n:")
            nodes = store.nodes_for_label(label)
            if "relevance_score" in query:
                nodes = [n for n in nodes if n.get("relevance_score", 1.0) < params.get("min_relevance", 0)]
            return FakeResult([{"cnt": len(nodes)}])

        if "MATCH (n:`" in query and "DETACH DELETE n" in query:
            label = _backtick_after(query, "MATCH (n:")
            if "relevance_score" in query:
                to_remove = [
                    nid for nid, n in store.nodes.items()
                    if store.node_label.get(nid) == label and n.get("relevance_score", 1.0) < params.get("min_relevance", 0)
                ]
            else:
                to_remove = [nid for nid, n in store.nodes.items() if store.node_label.get(nid) == label]
            for nid in to_remove:
                store.nodes.pop(nid, None)
                store.node_label.pop(nid, None)
            store.edges = [e for e in store.edges if e["source"] not in to_remove and e["target"] not in to_remove]
            return FakeResult([])

        raise NotImplementedError(f"FakeTx has no handler for query:\n{query}")


class FakeSession:
    def __init__(self, store: FakeGraphStore) -> None:
        self.store = store

    async def __aenter__(self) -> "FakeSession":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None

    async def close(self) -> None:
        return None

    async def execute_write(self, fn):
        return await fn(FakeTx(self.store))

    async def execute_read(self, fn):
        return await fn(FakeTx(self.store))

    async def run(self, query: str, params: Optional[Dict[str, Any]] = None) -> FakeResult:
        return await FakeTx(self.store).run(query, params)


class FakeDriver:
    """One store per FakeDriver — a single instance is enough for both the
    shared knowledge-base graph and one or more session graphs, since
    ContextGraphManager's namespacing already keeps them apart by label
    (mirrors one real Neo4j database shared by every namespace)."""

    def __init__(self) -> None:
        self.store = FakeGraphStore()

    def session(self) -> FakeSession:
        return FakeSession(self.store)

    async def verify_connectivity(self) -> None:
        return None
