"""Node and edge type definitions for the Neo4j Context Graph.

The Context Graph is the agent's live working memory: instead of a flat
message history, retrieved evidence, reasoning steps, and tool calls are
stored as a typed graph so the agent can traverse *relationships* between
what it has learned (e.g. "this BIA decision was overturned by that circuit
opinion") rather than just re-reading a transcript.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional


class NodeType(str, Enum):
    QUERY = "QueryNode"
    ENTITY = "EntityNode"  # BIA decision, circuit case, statute, USCIS memo
    CHUNK = "ChunkNode"  # retrieved text chunk
    REASONING = "ReasoningNode"  # agent reasoning step
    TOOL_CALL = "ToolCallNode"  # tool invoked + result


class EdgeType(str, Enum):
    CITES = "cites"
    OVERTURNS = "overturns"
    CIRCUIT_SPLIT_WITH = "circuit_split_with"
    SUPERSEDED_BY = "superseded_by"
    ESTABLISHES_STANDARD = "establishes_standard"
    APPLIES_IN = "applies_in"
    SUPPORTS = "supports"  # chunk -> entity
    RETRIEVED_FOR = "retrieved_for"  # chunk -> query
    REASONED_FROM = "reasoned_from"  # reasoning -> chunk/entity
    TOOL_USED = "tool_used"  # query -> tool call


class EntitySubtype(str, Enum):
    BIA_DECISION = "bia_decision"
    CIRCUIT_OPINION = "circuit_opinion"
    USCIS_POLICY = "uscis_policy"
    INA_STATUTE = "ina_statute"
    CFR_REGULATION = "cfr_regulation"
    COUNTRY_CONDITIONS = "country_conditions"


@dataclass
class GraphNode:
    id: str
    type: NodeType
    label: str
    properties: Dict[str, Any]
    relevance_score: float = 1.0
    timestamp: float = 0.0

    def __post_init__(self) -> None:
        if self.properties is None:
            self.properties = {}


@dataclass
class GraphEdge:
    source_id: str
    target_id: str
    type: EdgeType
    weight: float = 1.0
    properties: Optional[Dict[str, Any]] = field(default=None)

    def __post_init__(self) -> None:
        if self.properties is None:
            self.properties = {}
