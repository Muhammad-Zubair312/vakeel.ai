"""Extracts structured US-immigration-law entities from document text using
DeepSeek in JSON mode — the cheapest tier of the LLM router, since
ingestion runs over thousands of documents and entity extraction doesn't
need frontier-model reasoning."""

import json
import logging
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI
from pydantic import BaseModel, Field, ValidationError

from app.config import Settings, get_settings
from app.ingestion.models import ExtractedEntity, ExtractionResult

logger = logging.getLogger("vakeel.ingestion.extractor")

_MAX_INPUT_CHARS = 20_000
_DEFAULT_MODEL = "deepseek-v4-flash"

_SYSTEM_PROMPT = """You are a US immigration law analyst. Extract structured \
entities from the legal document below. Respond with ONLY a JSON object \
matching this exact schema — no prose, no markdown fences:

{
  "entities": [
    {
      "name": "string — full case/policy name",
      "type": "bia_decision | circuit_opinion | uscis_policy | ina_statute | cfr_regulation | country_conditions",
      "citation": "string or null",
      "court": "string or null",
      "date": "string or null",
      "ruling_outcome": "string or null",
      "visa_categories": ["string", ...],
      "legal_principles": ["string", ...]
    }
  ],
  "ina_sections": ["string", ...],
  "cfr_sections": ["string", ...],
  "visa_categories": ["string", ...],
  "circuits_mentioned": ["string", ...],
  "is_precedential": true | false
}

Only extract entities that are actually discussed in the text, not merely \
mentioned in a passing citation list. If a field is unknown, use null (not \
an empty string)."""


class _EntitySchema(BaseModel):
    name: str
    type: str
    citation: Optional[str] = None
    court: Optional[str] = None
    date: Optional[str] = None
    ruling_outcome: Optional[str] = None
    visa_categories: List[str] = Field(default_factory=list)
    legal_principles: List[str] = Field(default_factory=list)


class _ExtractionSchema(BaseModel):
    entities: List[_EntitySchema] = Field(default_factory=list)
    ina_sections: List[str] = Field(default_factory=list)
    cfr_sections: List[str] = Field(default_factory=list)
    visa_categories: List[str] = Field(default_factory=list)
    circuits_mentioned: List[str] = Field(default_factory=list)
    is_precedential: bool = False


class ImmigrationEntityExtractor:
    """Extracts immigration-law entities from document text via DeepSeek."""

    def __init__(self, settings: Optional[Settings] = None, model_name: str = _DEFAULT_MODEL):
        self._settings = settings or get_settings()
        self._model_name = model_name
        self._client = AsyncOpenAI(
            api_key=self._settings.DEEPSEEK_API_KEY,
            base_url=self._settings.DEEPSEEK_BASE_URL,
        )

    async def extract(self, text: str, document_meta: Dict[str, Any]) -> ExtractionResult:
        truncated = text[:_MAX_INPUT_CHARS]
        meta_line = ", ".join(f"{k}={v}" for k, v in document_meta.items())

        try:
            response = await self._client.chat.completions.create(
                model=self._model_name,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": f"Document metadata: {meta_line}\n\nDocument text:\n{truncated}"},
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            raw = response.choices[0].message.content or "{}"
            payload = json.loads(raw)
            parsed = _ExtractionSchema.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning(
                "extractor.parse_failed",
                extra={"error": str(exc), "document": document_meta.get("source_id")},
            )
            return ExtractionResult()
        except Exception as exc:  # noqa: BLE001 — an LLM/network failure shouldn't crash ingestion
            logger.error(
                "extractor.llm_call_failed",
                extra={"error": str(exc), "document": document_meta.get("source_id")},
            )
            return ExtractionResult()

        return ExtractionResult(
            entities=[
                ExtractedEntity(
                    name=e.name,
                    type=e.type,
                    citation=e.citation,
                    court=e.court,
                    date=e.date,
                    ruling_outcome=e.ruling_outcome,
                    visa_categories=e.visa_categories,
                    legal_principles=e.legal_principles,
                )
                for e in parsed.entities
            ],
            ina_sections=parsed.ina_sections,
            cfr_sections=parsed.cfr_sections,
            visa_categories=parsed.visa_categories,
            circuits_mentioned=parsed.circuits_mentioned,
            is_precedential=parsed.is_precedential,
        )
