"""Detects legal relationships (cites, overturns, circuit splits, etc.)
between a newly ingested document and legal authorities already known to the
knowledge graph, using DeepSeek."""

import json
import logging
from typing import List, Optional

from openai import AsyncOpenAI
from pydantic import BaseModel, Field, ValidationError

from app.config import Settings, get_settings
from app.graph.schema import EdgeType
from app.ingestion.models import DetectedRelationship, ExtractedEntity, ParsedDocument

logger = logging.getLogger("vakeel.ingestion.relationships")

_MAX_INPUT_CHARS = 20_000
_MAX_KNOWN_ENTITIES = 50
_DEFAULT_MODEL = "deepseek-v4-flash"

_VALID_EDGE_TYPES = {e.value for e in EdgeType}

_SYSTEM_PROMPT_TEMPLATE = """You are a US immigration law analyst. Compare the \
source document below against the list of already-known legal authorities \
and identify how the source document relates to each one it actually \
discusses.

Respond with ONLY a JSON object — no prose, no markdown fences:

{{
  "relationships": [
    {{
      "target_name": "string — must exactly match one of the known authorities listed",
      "relationship_type": "one of: {edge_types}",
      "detail": "string — one sentence describing the relationship, or null",
      "confidence": 0.0 to 1.0
    }}
  ]
}}

Only report a relationship if the source document text actually states it \
(e.g. explicitly cites, overturns, or distinguishes the authority) — do not \
infer a relationship from topical similarity alone. If nothing relates, \
return {{"relationships": []}}."""


class _RelationshipSchema(BaseModel):
    target_name: str
    relationship_type: str
    detail: Optional[str] = None
    confidence: float = 1.0


class _RelationshipsResponseSchema(BaseModel):
    relationships: List[_RelationshipSchema] = Field(default_factory=list)


class RelationshipDetector:
    """Detects cites/overturns/circuit-split/etc. relationships via DeepSeek."""

    def __init__(self, settings: Optional[Settings] = None, model_name: str = _DEFAULT_MODEL):
        self._settings = settings or get_settings()
        self._client = AsyncOpenAI(
            api_key=self._settings.DEEPSEEK_API_KEY,
            base_url=self._settings.DEEPSEEK_BASE_URL,
        )
        self._model_name = model_name

    async def detect(
        self, source_doc: ParsedDocument, existing_entities: List[ExtractedEntity]
    ) -> List[DetectedRelationship]:
        if not existing_entities:
            return []

        known = existing_entities[:_MAX_KNOWN_ENTITIES]
        known_list = "\n".join(
            f"- {e.name}" + (f" ({e.citation})" if e.citation else "") for e in known
        )

        system_prompt = _SYSTEM_PROMPT_TEMPLATE.format(edge_types=", ".join(sorted(_VALID_EDGE_TYPES)))
        human_prompt = (
            f"Known authorities:\n{known_list}\n\n"
            f"Source document ({source_doc.title}):\n{source_doc.text[:_MAX_INPUT_CHARS]}"
        )

        try:
            response = await self._client.chat.completions.create(
                model=self._model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": human_prompt},
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            raw = response.choices[0].message.content or "{}"
            payload = json.loads(raw)
            parsed = _RelationshipsResponseSchema.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning(
                "relationships.parse_failed",
                extra={"error": str(exc), "document": source_doc.source_id},
            )
            return []
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "relationships.llm_call_failed",
                extra={"error": str(exc), "document": source_doc.source_id},
            )
            return []

        results: List[DetectedRelationship] = []
        for rel in parsed.relationships:
            if rel.relationship_type not in _VALID_EDGE_TYPES:
                logger.warning(
                    "relationships.unknown_edge_type",
                    extra={"type": rel.relationship_type, "document": source_doc.source_id},
                )
                continue
            results.append(
                DetectedRelationship(
                    source_name=source_doc.title,
                    target_name=rel.target_name,
                    relationship_type=rel.relationship_type,
                    detail=rel.detail,
                    confidence=rel.confidence,
                )
            )

        return results
