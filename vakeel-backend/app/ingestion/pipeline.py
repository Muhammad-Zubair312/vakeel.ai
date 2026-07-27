"""Orchestrates the full ingest: parse -> chunk -> extract entities ->
detect relationships -> write to Neo4j (shared knowledge graph) + ChromaDB
(vector index), logging cost/latency per document to Langfuse.

The ingested corpus (BIA decisions, circuit opinions, USCIS policy) is
*shared, permanent* knowledge — every firm's live research session queries
the same graph. That's a different namespace than the per-(firm, session)
working-memory graph ContextGraphManager otherwise creates, so this module
pins it to one fixed, stable namespace instead of a session-scoped one.
"""

import logging
import time
from typing import Any, Dict, Optional

import httpx

from app.config import Settings, get_settings
from app.graph.context_graph import ContextGraphManager
from app.graph.schema import EdgeType, GraphNode, NodeType
from app.ingestion.chunker import LegalDocumentChunker
from app.ingestion.courtlistener import CourtListenerClient
from app.ingestion.extractor import ImmigrationEntityExtractor
from app.ingestion.models import (
    ExtractedEntity,
    ExtractionResult,
    IngestResult,
    IngestSummary,
    Opinion,
    ParsedDocument,
)
from app.ingestion.parser import LegalDocumentParser
from app.ingestion.relationships import RelationshipDetector

logger = logging.getLogger("vakeel.ingestion.pipeline")

# The permanent, shared legal-knowledge graph lives in one stable namespace —
# distinct from the per-(firm, session) namespaces ContextGraphManager
# otherwise creates for live agent working memory.
_KB_FIRM_ID = "global"
_KB_SESSION_ID = "knowledge_base"

_CHROMA_COLLECTION = "immigration_legal_corpus"
_EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# Rough per-1K-token DeepSeek pricing, used only for the cost estimate
# logged per document.
_DEEPSEEK_COST_PER_1K_INPUT = 0.00014
_DEEPSEEK_COST_PER_1K_OUTPUT = 0.00028
_ASSUMED_OUTPUT_TOKENS_PER_CALL = 500
_LLM_CALLS_PER_DOCUMENT = 2  # one extract() call + one detect() call


class IngestionPipeline:
    """Parses, chunks, extracts entities/relationships from, and indexes one
    source document at a time into the shared Vakeel.ai legal knowledge graph."""

    def __init__(
        self,
        driver: Any,
        chroma_client: Any,
        settings: Optional[Settings] = None,
        courtlistener_client: Optional[CourtListenerClient] = None,
        langfuse_client: Optional[Any] = None,
    ):
        self._settings = settings or get_settings()

        self.kb_graph = ContextGraphManager(driver, firm_id=_KB_FIRM_ID, session_id=_KB_SESSION_ID)
        self.chroma_client = chroma_client
        self.courtlistener = courtlistener_client or CourtListenerClient(self._settings)
        self.parser = LegalDocumentParser()
        self.chunker = LegalDocumentChunker()
        self.extractor = ImmigrationEntityExtractor(self._settings)
        self.relationship_detector = RelationshipDetector(self._settings)
        self.langfuse = langfuse_client

        # Use ChromaDB's built-in embedding function (onnxruntime, no PyTorch needed).
        from app.ingestion.embeddings import OnnxEmbeddings

        self.embeddings = OnnxEmbeddings()

        self._collection = None

    async def aclose(self) -> None:
        await self.courtlistener.aclose()

    # ------------------------------------------------------------------
    # Public ingest entry points
    # ------------------------------------------------------------------

    async def ingest_opinion(self, opinion_id: int, opinion: Optional[Opinion] = None) -> IngestResult:
        # If the caller already has an Opinion from a /search/ result (which
        # embeds a real case_name), reuse it instead of re-fetching from
        # /opinions/{id}/ — that detail endpoint returns `cluster` as a bare
        # URL string, not an embedded object, so re-deriving case_name from
        # it always falls back to "Unknown" (see CourtListenerClient._to_opinion).
        if opinion is None:
            opinion = await self.courtlistener.get_opinion(opinion_id)
        if not opinion.plain_text:
            opinion.plain_text = await self.courtlistener.get_opinion_text(opinion_id)

        parsed = self.parser.parse_courtlistener_opinion(opinion)
        return await self._ingest_parsed_document(parsed)

    async def ingest_uscis_policy_manual(self, url: str) -> IngestResult:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            html = response.text

        parsed = self.parser.parse_uscis_html(html, url=url)
        return await self._ingest_parsed_document(parsed)

    async def ingest_pdf(self, pdf_path: str, doc_type: str = "pdf") -> IngestResult:
        parsed = self.parser.parse_pdf(pdf_path, doc_type=doc_type)
        return await self._ingest_parsed_document(parsed)

    async def run_full_immigration_ingest(self) -> IngestSummary:
        """Pull BIA precedent decisions + immigration-relevant circuit
        opinions from CourtListener and ingest all of them."""
        summary = IngestSummary()

        bia_opinions = await self.courtlistener.get_bia_precedent_decisions()
        circuit_opinions = await self.courtlistener.search_immigration_opinions()

        for opinion in [*bia_opinions, *circuit_opinions]:
            source_id = f"courtlistener:{opinion.id}"
            try:
                if not opinion.plain_text:
                    opinion.plain_text = await self.courtlistener.get_opinion_text(opinion.id)
                parsed = self.parser.parse_courtlistener_opinion(opinion)
                result = await self._ingest_parsed_document(parsed)
            except Exception as exc:  # noqa: BLE001 — one bad document shouldn't abort the batch
                logger.exception("pipeline.full_ingest_document_failed", extra={"source_id": source_id})
                result = IngestResult(
                    source_id=source_id,
                    document_title=opinion.case_name,
                    entities_created=0,
                    chunks_created=0,
                    relationships_created=0,
                    cost_usd=0.0,
                    latency_ms=0,
                    error=str(exc),
                )
            summary.add(result)

        return summary

    # ------------------------------------------------------------------
    # Shared ingest logic
    # ------------------------------------------------------------------

    async def _ingest_parsed_document(self, parsed: ParsedDocument) -> IngestResult:
        start = time.monotonic()

        existing_id = await self.kb_graph.find_node_by_property(
            NodeType.ENTITY, "source_id", parsed.source_id
        )
        if existing_id is not None:
            logger.info("pipeline.skip_already_ingested", extra={"source_id": parsed.source_id})
            return IngestResult(
                source_id=parsed.source_id,
                document_title=parsed.title,
                entities_created=0,
                chunks_created=0,
                relationships_created=0,
                cost_usd=0.0,
                latency_ms=int((time.monotonic() - start) * 1000),
                skipped=True,
            )

        try:
            result = await self._do_ingest(parsed, start)
            self._log_to_langfuse(parsed, result)
            return result
        except Exception as exc:  # noqa: BLE001 — one bad document shouldn't crash a batch run
            logger.exception("pipeline.ingest_failed", extra={"source_id": parsed.source_id})
            return IngestResult(
                source_id=parsed.source_id,
                document_title=parsed.title,
                entities_created=0,
                chunks_created=0,
                relationships_created=0,
                cost_usd=0.0,
                latency_ms=int((time.monotonic() - start) * 1000),
                error=str(exc),
            )

    async def _do_ingest(self, parsed: ParsedDocument, start: float) -> IngestResult:
        extraction = await self.extractor.extract(
            parsed.text,
            {"source_id": parsed.source_id, "title": parsed.title, "doc_type": parsed.doc_type},
        )

        entity_ids, entities_created = await self._write_entities(parsed, extraction)
        chunks_created = await self._write_chunks(parsed)
        relationships_created = await self._write_relationships(parsed, entity_ids)

        return IngestResult(
            source_id=parsed.source_id,
            document_title=parsed.title,
            entities_created=entities_created,
            chunks_created=chunks_created,
            relationships_created=relationships_created,
            cost_usd=self._estimate_cost(parsed.text),
            latency_ms=int((time.monotonic() - start) * 1000),
        )

    async def _write_entities(
        self, parsed: ParsedDocument, extraction: ExtractionResult
    ) -> tuple[Dict[str, str], int]:
        """Always creates/merges one entity representing the document itself
        (the only one carrying source_id, so idempotency checks always have
        exactly one node to find), plus one per additional entity the
        extractor discovered the document discussing."""
        primary_node = GraphNode(
            id="",
            type=NodeType.ENTITY,
            label=parsed.title,
            properties={
                "subtype": parsed.doc_type,
                "citation": parsed.citation_string,
                "court": parsed.court,
                "date": parsed.date,
                "source_id": parsed.source_id,
                "url": parsed.url,
                "is_precedential": extraction.is_precedential,
            },
            relevance_score=1.0,
        )
        primary_id = await self.kb_graph.add_entity(primary_node)

        entity_ids: Dict[str, str] = {parsed.title: primary_id}
        entities_created = 1

        for extracted in extraction.entities:
            if extracted.name.strip().lower() == parsed.title.strip().lower():
                continue  # already represented by the primary entity above

            node = GraphNode(
                id="",
                type=NodeType.ENTITY,
                label=extracted.name,
                properties={
                    "subtype": extracted.type,
                    "citation": extracted.citation,
                    "court": extracted.court,
                    "date": extracted.date,
                    "ruling_outcome": extracted.ruling_outcome,
                    "visa_categories": extracted.visa_categories,
                    "legal_principles": extracted.legal_principles,
                },
                relevance_score=0.8,  # discovered via mention, not the ingested document itself
            )
            node_id = await self.kb_graph.add_entity(node)
            entity_ids[extracted.name] = node_id
            entities_created += 1

        return entity_ids, entities_created

    async def _write_chunks(self, parsed: ParsedDocument) -> int:
        chunks = self.chunker.chunk(parsed.text)
        if not chunks:
            return 0

        # Embed the small child texts for precise vector search.
        vectors = await self.embeddings.aembed_documents([c.text for c in chunks])
        collection = await self._get_collection()

        # Store parent_text and parent_id in metadata so the retriever can
        # transparently swap in the full parent paragraph at query time
        # (the "small-to-big" / parent-child retrieval strategy).
        metadatas = []
        for c in chunks:
            meta: dict = {
                "source_id": parsed.source_id,
                "title": parsed.title,
                "doc_type": parsed.doc_type,
                "chunk_index": c.index,
                "case_name": parsed.title,
            }
            # Propagate parent context if the chunker produced it.
            parent_text = (c.metadata or {}).get("parent_text")
            parent_id   = (c.metadata or {}).get("parent_id")
            if parent_text:
                meta["parent_text"] = parent_text
            if parent_id:
                meta["parent_id"] = parent_id
            metadatas.append(meta)

        await collection.upsert(
            ids=[f"{parsed.source_id}:chunk:{c.index}" for c in chunks],
            embeddings=vectors,
            documents=[c.text for c in chunks],
            metadatas=metadatas,
        )

        # Add chunks to the KB graph using the small child text for dedup,
        # but log the richer parent text as the canonical content.
        for chunk in chunks:
            parent_text = (chunk.metadata or {}).get("parent_text") or chunk.text
            await self.kb_graph.add_chunk(parent_text, source=parsed.title, relevance=1.0)

        return len(chunks)

    async def _write_relationships(self, parsed: ParsedDocument, entity_ids: Dict[str, str]) -> int:
        primary_id = entity_ids.get(parsed.title)
        if primary_id is None:
            return 0

        known_entities = await self.kb_graph.list_nodes(NodeType.ENTITY, limit=200)
        known_as_extracted = [
            ExtractedEntity(
                name=n.label,
                type=str(n.properties.get("subtype", "")),
                citation=n.properties.get("citation"),
            )
            for n in known_entities
            if n.label not in entity_ids  # don't compare the document against entities it just created
        ]

        relationships = await self.relationship_detector.detect(parsed, known_as_extracted)

        relationships_created = 0
        for rel in relationships:
            target_id = await self.kb_graph.find_node_by_property(NodeType.ENTITY, "name", rel.target_name)
            if target_id is None:
                continue
            try:
                edge_type = EdgeType(rel.relationship_type)
            except ValueError:
                continue

            await self.kb_graph.add_edge(
                primary_id, target_id, edge_type, detail=rel.detail, confidence=rel.confidence
            )
            relationships_created += 1

        return relationships_created

    # ------------------------------------------------------------------

    async def _get_collection(self) -> Any:
        if self._collection is None:
            self._collection = await self.chroma_client.get_or_create_collection(_CHROMA_COLLECTION)
        return self._collection

    @staticmethod
    def _estimate_cost(document_text: str) -> float:
        chars_processed = len(document_text) * _LLM_CALLS_PER_DOCUMENT
        input_tokens = chars_processed / 4
        output_tokens = _ASSUMED_OUTPUT_TOKENS_PER_CALL * _LLM_CALLS_PER_DOCUMENT
        return (
            (input_tokens / 1000) * _DEEPSEEK_COST_PER_1K_INPUT
            + (output_tokens / 1000) * _DEEPSEEK_COST_PER_1K_OUTPUT
        )

    def _log_to_langfuse(self, parsed: ParsedDocument, result: IngestResult) -> None:
        if self.langfuse is None:
            return
        try:
            self.langfuse.trace(
                name="ingestion.ingest_document",
                input={"source_id": parsed.source_id, "title": parsed.title, "doc_type": parsed.doc_type},
                output={
                    "entities_created": result.entities_created,
                    "chunks_created": result.chunks_created,
                    "relationships_created": result.relationships_created,
                },
                metadata={"latency_ms": result.latency_ms, "cost_usd": result.cost_usd},
            )
        except Exception as exc:  # noqa: BLE001 — tracing failures must never break ingestion
            logger.warning("pipeline.langfuse_log_failed", extra={"error": str(exc)})
