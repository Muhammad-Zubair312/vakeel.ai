"""Unit tests for RelationshipDetector (app/ingestion/relationships.py).
Mocks the Gemini client entirely — no GOOGLE_API_KEY network calls, same
__new__() bypass pattern as test_extractor.py."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.ingestion.models import ExtractedEntity, ParsedDocument
from app.ingestion.relationships import RelationshipDetector

pytestmark = pytest.mark.unit


@pytest.fixture
def detector() -> RelationshipDetector:
    instance = RelationshipDetector.__new__(RelationshipDetector)
    instance._settings = None
    instance._llm = SimpleNamespace(ainvoke=AsyncMock())
    return instance


def _doc(**overrides) -> ParsedDocument:
    defaults = dict(
        title="Matter of A-B-",
        court="BIA",
        date="2018-06-11",
        text="This decision cites Matter of L-E-A- and distinguishes it on the facts.",
        citation_string="27 I&N Dec. 316",
        url=None,
        source_id="courtlistener:9061779",
        doc_type="bia_decision",
    )
    defaults.update(overrides)
    return ParsedDocument(**defaults)


async def test_detect_returns_empty_when_no_known_entities(detector: RelationshipDetector) -> None:
    result = await detector.detect(_doc(), [])
    assert result == []
    detector._llm.ainvoke.assert_not_called()


async def test_detect_parses_valid_relationship(detector: RelationshipDetector) -> None:
    payload = {
        "relationships": [
            {"target_name": "Matter of L-E-A-", "relationship_type": "cites", "detail": "cites for PSG framework", "confidence": 0.9}
        ]
    }
    detector._llm.ainvoke.return_value = SimpleNamespace(content=json.dumps(payload))

    known = [ExtractedEntity(name="Matter of L-E-A-", type="bia_decision", citation="27 I&N Dec. 581")]
    result = await detector.detect(_doc(), known)

    assert len(result) == 1
    assert result[0].source_name == "Matter of A-B-"
    assert result[0].target_name == "Matter of L-E-A-"
    assert result[0].relationship_type == "cites"
    assert result[0].confidence == 0.9


async def test_detect_drops_unknown_edge_type(detector: RelationshipDetector) -> None:
    payload = {"relationships": [{"target_name": "Matter of L-E-A-", "relationship_type": "NOT_A_REAL_EDGE_TYPE"}]}
    detector._llm.ainvoke.return_value = SimpleNamespace(content=json.dumps(payload))

    known = [ExtractedEntity(name="Matter of L-E-A-", type="bia_decision")]
    result = await detector.detect(_doc(), known)

    assert result == []


async def test_detect_handles_malformed_json_gracefully(detector: RelationshipDetector) -> None:
    detector._llm.ainvoke.return_value = SimpleNamespace(content="not valid json {{{")

    known = [ExtractedEntity(name="Matter of L-E-A-", type="bia_decision")]
    result = await detector.detect(_doc(), known)

    assert result == []


async def test_detect_handles_llm_call_failure_gracefully(detector: RelationshipDetector) -> None:
    detector._llm.ainvoke.side_effect = RuntimeError("network error")

    known = [ExtractedEntity(name="Matter of L-E-A-", type="bia_decision")]
    result = await detector.detect(_doc(), known)

    assert result == []


async def test_detect_caps_known_entities_sent_to_prompt(detector: RelationshipDetector) -> None:
    from app.ingestion.relationships import _MAX_KNOWN_ENTITIES

    detector._llm.ainvoke.return_value = SimpleNamespace(content=json.dumps({"relationships": []}))
    known = [ExtractedEntity(name=f"Entity {i}", type="bia_decision") for i in range(_MAX_KNOWN_ENTITIES + 10)]

    await detector.detect(_doc(), known)

    call_args = detector._llm.ainvoke.call_args
    messages = call_args.args[0]
    human_message = next(content for role, content in messages if role == "human")
    assert f"Entity {_MAX_KNOWN_ENTITIES + 5}" not in human_message
    assert f"Entity {_MAX_KNOWN_ENTITIES - 1}" in human_message
