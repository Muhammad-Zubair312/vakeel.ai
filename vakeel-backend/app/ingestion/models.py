"""Shared dataclasses passed between ingestion pipeline stages.

Kept in one module (rather than defined per-file) because parser.py,
chunker.py, extractor.py, relationships.py, and pipeline.py all consume and
produce these same shapes — importing from a single place avoids circular
imports between those modules.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Opinion:
    """A single opinion/document as returned by the CourtListener API."""

    id: int
    case_name: str
    court: str
    date_filed: Optional[str]
    citation: Optional[str]
    absolute_url: Optional[str]
    download_url: Optional[str]
    plain_text: Optional[str] = None
    is_precedential: bool = False
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ParsedDocument:
    """Uniform representation of a source document, regardless of origin
    (CourtListener JSON, a PDF on disk, or scraped USCIS Policy Manual HTML)."""

    title: str
    court: Optional[str]
    date: Optional[str]
    text: str
    citation_string: Optional[str]
    url: Optional[str]
    source_id: str  # stable external id, e.g. "courtlistener:12345" or "pdf:/data/x.pdf"
    doc_type: str  # "bia_decision" | "circuit_opinion" | "uscis_policy" | "pdf"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Chunk:
    text: str
    index: int
    start_char: int
    end_char: int
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExtractedEntity:
    name: str
    type: str
    citation: Optional[str] = None
    court: Optional[str] = None
    date: Optional[str] = None
    ruling_outcome: Optional[str] = None
    visa_categories: List[str] = field(default_factory=list)
    legal_principles: List[str] = field(default_factory=list)


@dataclass
class ExtractionResult:
    entities: List[ExtractedEntity] = field(default_factory=list)
    ina_sections: List[str] = field(default_factory=list)
    cfr_sections: List[str] = field(default_factory=list)
    visa_categories: List[str] = field(default_factory=list)
    circuits_mentioned: List[str] = field(default_factory=list)
    is_precedential: bool = False


@dataclass
class DetectedRelationship:
    source_name: str  # the source document's own title/citation
    target_name: str  # name of the related (already-known) entity
    relationship_type: str  # an EdgeType value
    detail: Optional[str] = None
    confidence: float = 1.0


@dataclass
class IngestResult:
    source_id: str
    document_title: str
    entities_created: int
    chunks_created: int
    relationships_created: int
    cost_usd: float
    latency_ms: int
    skipped: bool = False
    error: Optional[str] = None


@dataclass
class IngestSummary:
    documents_processed: int = 0
    documents_skipped: int = 0
    entities_created: int = 0
    relationships_created: int = 0
    chunks_created: int = 0
    total_cost_usd: float = 0.0
    errors: List[str] = field(default_factory=list)

    def add(self, result: IngestResult) -> None:
        if result.skipped:
            self.documents_skipped += 1
            return
        if result.error:
            self.errors.append(f"{result.source_id}: {result.error}")
            return
        self.documents_processed += 1
        self.entities_created += result.entities_created
        self.relationships_created += result.relationships_created
        self.chunks_created += result.chunks_created
        self.total_cost_usd += result.cost_usd
