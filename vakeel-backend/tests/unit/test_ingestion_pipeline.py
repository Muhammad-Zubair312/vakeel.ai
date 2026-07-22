"""Unit tests for IngestionPipeline (app/ingestion/pipeline.py) — the
courtlistener client is a hand-rolled stub (no network), the Gemini-backed
extractor/relationship-detector/embeddings classes are monkeypatched at
their import site before IngestionPipeline() is constructed (their real
__init__ would otherwise build live Google GenAI clients), and Neo4j/Chroma
are the same fakes the rest of the suite uses."""

import json
from types import SimpleNamespace
from typing import Dict, List
from unittest.mock import AsyncMock

import pytest

from app.ingestion.models import Opinion
from app.ingestion.pipeline import IngestionPipeline
from tests.fixtures.fake_infra import FakeChromaClient
from tests.fixtures.fake_neo4j import FakeDriver

pytestmark = pytest.mark.unit


class _FakeChatModel:
    def __init__(self, *args, **kwargs) -> None:
        self.ainvoke = AsyncMock(return_value=SimpleNamespace(content=json.dumps({"entities": [], "ina_sections": [], "cfr_sections": [], "visa_categories": [], "circuits_mentioned": [], "is_precedential": False})))


class _FakeEmbeddingsModel:
    def __init__(self, *args, **kwargs) -> None:
        pass

    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        return [[0.01] * 8 for _ in texts]

    async def aembed_query(self, text: str) -> List[float]:
        return [0.01] * 8


class _StubCourtListenerClient:
    def __init__(self, opinions_by_id: Dict[int, Opinion]) -> None:
        self._opinions_by_id = opinions_by_id

    async def get_opinion(self, opinion_id: int) -> Opinion:
        return self._opinions_by_id[opinion_id]

    async def get_opinion_text(self, opinion_id: int) -> str:
        return self._opinions_by_id[opinion_id].plain_text or ""

    async def get_bia_precedent_decisions(self, limit: int = 200) -> List[Opinion]:
        return list(self._opinions_by_id.values())

    async def search_immigration_opinions(self, circuit=None, limit: int = 200) -> List[Opinion]:
        return []

    async def aclose(self) -> None:
        pass


def _opinion(id_: int, **overrides) -> Opinion:
    defaults = dict(
        id=id_,
        case_name=f"Matter of Test-{id_}",
        court="BIA",
        date_filed="2020-01-01",
        citation=f"2{id_} I&N Dec. 100",
        absolute_url=f"/opinion/{id_}/",
        download_url=None,
        plain_text=f"Held: this is the holding of opinion {id_}.",
        is_precedential=True,
    )
    defaults.update(overrides)
    return Opinion(**defaults)


@pytest.fixture
def pipeline(monkeypatch: pytest.MonkeyPatch, mock_neo4j: FakeDriver, mock_chromadb: FakeChromaClient):
    monkeypatch.setattr("app.ingestion.extractor.ChatGoogleGenerativeAI", _FakeChatModel)
    monkeypatch.setattr("app.ingestion.relationships.ChatGoogleGenerativeAI", _FakeChatModel)
    monkeypatch.setattr("langchain_google_genai.GoogleGenerativeAIEmbeddings", _FakeEmbeddingsModel)

    courtlistener = _StubCourtListenerClient({1001: _opinion(1001)})
    return IngestionPipeline(mock_neo4j, mock_chromadb, courtlistener_client=courtlistener)


async def test_ingest_opinion_creates_entity_and_chunks(pipeline: IngestionPipeline) -> None:
    result = await pipeline.ingest_opinion(1001)

    assert result.skipped is False
    assert result.error is None
    assert result.entities_created >= 1
    assert result.chunks_created >= 1
    assert result.cost_usd > 0
    assert result.document_title == "Matter of Test-1001"


async def test_ingest_opinion_is_idempotent(pipeline: IngestionPipeline) -> None:
    first = await pipeline.ingest_opinion(1001)
    second = await pipeline.ingest_opinion(1001)

    assert first.skipped is False
    assert second.skipped is True
    assert second.entities_created == 0


async def test_ingest_opinion_extracts_additional_entities_and_relationships(
    monkeypatch: pytest.MonkeyPatch, mock_neo4j: FakeDriver, mock_chromadb: FakeChromaClient
) -> None:
    monkeypatch.setattr("app.ingestion.extractor.ChatGoogleGenerativeAI", _FakeChatModel)
    monkeypatch.setattr("app.ingestion.relationships.ChatGoogleGenerativeAI", _FakeChatModel)
    monkeypatch.setattr("langchain_google_genai.GoogleGenerativeAIEmbeddings", _FakeEmbeddingsModel)

    courtlistener = _StubCourtListenerClient({2001: _opinion(2001)})
    pipeline = IngestionPipeline(mock_neo4j, mock_chromadb, courtlistener_client=courtlistener)

    # First, seed a related entity already in the shared KB graph so the
    # relationship detector has something to point at.
    from app.graph.schema import GraphNode, NodeType

    existing_id = await pipeline.kb_graph.add_entity(
        GraphNode(id="", type=NodeType.ENTITY, label="Matter of Prior-Case", properties={"subtype": "bia_decision"})
    )

    extraction_payload = {
        "entities": [{"name": "Related Statute INA 208", "type": "ina_statute", "citation": None, "court": None, "date": None, "ruling_outcome": None, "visa_categories": [], "legal_principles": []}],
        "ina_sections": ["208(a)"], "cfr_sections": [], "visa_categories": [], "circuits_mentioned": [], "is_precedential": True,
    }
    relationship_payload = {
        "relationships": [{"target_name": "Matter of Prior-Case", "relationship_type": "cites", "detail": "cites for standard", "confidence": 0.95}]
    }
    pipeline.extractor._llm.ainvoke.return_value = SimpleNamespace(content=json.dumps(extraction_payload))
    pipeline.relationship_detector._llm.ainvoke.return_value = SimpleNamespace(content=json.dumps(relationship_payload))

    result = await pipeline.ingest_opinion(2001)

    assert result.entities_created == 2  # the document itself + "Related Statute INA 208"
    assert result.relationships_created == 1
    assert existing_id  # sanity: the seeded node really was created


async def test_run_full_immigration_ingest_continues_after_one_document_fails(
    monkeypatch: pytest.MonkeyPatch, mock_neo4j: FakeDriver, mock_chromadb: FakeChromaClient
) -> None:
    monkeypatch.setattr("app.ingestion.extractor.ChatGoogleGenerativeAI", _FakeChatModel)
    monkeypatch.setattr("app.ingestion.relationships.ChatGoogleGenerativeAI", _FakeChatModel)
    monkeypatch.setattr("langchain_google_genai.GoogleGenerativeAIEmbeddings", _FakeEmbeddingsModel)

    good_opinion = _opinion(3001)
    broken_opinion = _opinion(3002, plain_text=None)  # forces get_opinion_text(), which we'll make explode

    courtlistener = _StubCourtListenerClient({3001: good_opinion, 3002: broken_opinion})

    async def _exploding_get_opinion_text(opinion_id: int) -> str:
        if opinion_id == 3002:
            raise RuntimeError("courtlistener request failed")
        return good_opinion.plain_text or ""

    courtlistener.get_opinion_text = _exploding_get_opinion_text  # type: ignore[method-assign]

    pipeline = IngestionPipeline(mock_neo4j, mock_chromadb, courtlistener_client=courtlistener)

    summary = await pipeline.run_full_immigration_ingest()

    assert summary.documents_processed == 1
    assert len(summary.errors) == 1
    assert "3002" in summary.errors[0]
