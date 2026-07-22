"""Unit tests for ImmigrationEntityExtractor (app/ingestion/extractor.py).
Mocks the Gemini client entirely — no GOOGLE_API_KEY network calls."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.ingestion.extractor import ImmigrationEntityExtractor

pytestmark = pytest.mark.unit


@pytest.fixture
def extractor() -> ImmigrationEntityExtractor:
    instance = ImmigrationEntityExtractor.__new__(ImmigrationEntityExtractor)
    instance._settings = None
    instance._model_name = "gemini-2.0-flash"
    instance._llm = SimpleNamespace(ainvoke=AsyncMock())
    return instance


async def test_extract_parses_valid_json_response(extractor: ImmigrationEntityExtractor) -> None:
    payload = {
        "entities": [
            {
                "name": "Matter of Simeio Solutions, LLC", "type": "bia_decision", "citation": "26 I&N Dec. 542",
                "court": "BIA", "date": "2015", "ruling_outcome": "amended petition required",
                "visa_categories": ["H-1B"], "legal_principles": ["portability requires same/similar SOC code"],
            }
        ],
        "ina_sections": ["214(n)"], "cfr_sections": ["8 CFR 214.2(h)"], "visa_categories": ["H-1B"],
        "circuits_mentioned": [], "is_precedential": True,
    }
    extractor._llm.ainvoke.return_value = SimpleNamespace(content=json.dumps(payload))

    result = await extractor.extract("full opinion text", {"source_id": "courtlistener:1"})

    assert len(result.entities) == 1
    assert result.entities[0].name == "Matter of Simeio Solutions, LLC"
    assert result.entities[0].citation == "26 I&N Dec. 542"
    assert result.ina_sections == ["214(n)"]
    assert result.is_precedential is True


async def test_extract_handles_malformed_json_gracefully(extractor: ImmigrationEntityExtractor) -> None:
    extractor._llm.ainvoke.return_value = SimpleNamespace(content="not valid json {{{")

    result = await extractor.extract("opinion text", {"source_id": "courtlistener:2"})

    assert result.entities == []
    assert result.is_precedential is False


async def test_extract_handles_schema_violation_gracefully(extractor: ImmigrationEntityExtractor) -> None:
    # Valid JSON, but "entities" isn't a list of the expected shape.
    extractor._llm.ainvoke.return_value = SimpleNamespace(content=json.dumps({"entities": "not-a-list"}))

    result = await extractor.extract("opinion text", {"source_id": "courtlistener:3"})

    assert result.entities == []


async def test_extract_handles_llm_call_failure_gracefully(extractor: ImmigrationEntityExtractor) -> None:
    extractor._llm.ainvoke.side_effect = RuntimeError("network error")

    result = await extractor.extract("opinion text", {"source_id": "courtlistener:4"})

    assert result.entities == []
    assert result.ina_sections == []


async def test_extract_handles_content_as_list_of_parts(extractor: ImmigrationEntityExtractor) -> None:
    # Some LangChain/Google response shapes return content as a list of
    # part dicts rather than a plain string — response_text() must handle both.
    payload = {"entities": [], "ina_sections": [], "cfr_sections": [], "visa_categories": [], "circuits_mentioned": [], "is_precedential": False}
    extractor._llm.ainvoke.return_value = SimpleNamespace(content=[{"text": json.dumps(payload)}])

    result = await extractor.extract("opinion text", {"source_id": "courtlistener:5"})

    assert result.entities == []
    assert result.is_precedential is False


async def test_extract_truncates_overlong_input(extractor: ImmigrationEntityExtractor) -> None:
    from app.ingestion.extractor import _MAX_INPUT_CHARS

    long_text = "x" * (_MAX_INPUT_CHARS + 5000)
    extractor._llm.ainvoke.return_value = SimpleNamespace(
        content=json.dumps({"entities": [], "ina_sections": [], "cfr_sections": [], "visa_categories": [], "circuits_mentioned": [], "is_precedential": False})
    )

    await extractor.extract(long_text, {"source_id": "courtlistener:6"})

    call_args = extractor._llm.ainvoke.call_args
    messages = call_args.args[0]
    human_message = next(content for role, content in messages if role == "human")
    # The prompt text sent to the model should not contain the full
    # untruncated input.
    assert len(human_message) < len(long_text)
