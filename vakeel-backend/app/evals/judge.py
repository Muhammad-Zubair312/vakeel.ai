"""LLM-as-judge — scores an agent answer against a golden-set question's
expected elements on 5 dimensions.

Uses DeepSeek (via app/agents/llm_client.py's call_llm) rather than
introducing a fourth LLM provider — Section 3 scoped DeepSeek-only to the
agent's own reasoning, but reusing the same client here keeps the codebase
to two LLM providers total (Google for embeddings/extraction, DeepSeek for
everything else) instead of three.
"""

import json
import logging
from dataclasses import dataclass
from typing import Any, Dict, List

from pydantic import BaseModel, Field, ValidationError

from app.agents.llm_client import call_llm
from app.evals.golden_set import GoldenQA

logger = logging.getLogger("vakeel.evals.judge")

_DEFAULT_MODEL_TIER = "deepseek-v4-flash"

JUDGE_SYSTEM_PROMPT = """You are an expert US immigration attorney evaluating an AI legal research tool.

Score the answer on each dimension (1-5):
1. accuracy — is the answer legally correct under current US immigration law?
2. citation_quality — are citations real, applicable, and correctly cited?
3. completeness — does it address all aspects of the question?
4. grounding — is every claim supported by the provided citations (not hallucinated)?
5. circuit_awareness — if relevant, did it correctly identify circuit differences? (score 5 if not relevant to this question)

Respond with ONLY a JSON object — no prose, no markdown fences:
{"accuracy": N, "citation_quality": N, "completeness": N, "grounding": N, "circuit_awareness": N, "explanation": "..."}"""


@dataclass
class JudgeScore:
    accuracy: int
    citation_quality: int
    completeness: int
    grounding: int
    circuit_awareness: int
    explanation: str

    @property
    def average(self) -> float:
        return (
            self.accuracy + self.citation_quality + self.completeness + self.grounding + self.circuit_awareness
        ) / 5


class _JudgeSchema(BaseModel):
    accuracy: int = Field(ge=1, le=5)
    citation_quality: int = Field(ge=1, le=5)
    completeness: int = Field(ge=1, le=5)
    grounding: int = Field(ge=1, le=5)
    circuit_awareness: int = Field(ge=1, le=5)
    explanation: str = ""


class LLMJudge:
    """Wraps a single DeepSeek call that grades one (question, answer,
    citations) triple against a golden-set item's expected elements."""

    def __init__(self, model_tier: str = _DEFAULT_MODEL_TIER):
        self.model_tier = model_tier

    async def evaluate(
        self, question: str, expected: GoldenQA, answer: str, citations: List[Dict[str, Any]]
    ) -> JudgeScore:
        prompt = (
            f"Question asked: {question}\n\n"
            f"Expected answer elements: {expected.expected_answer_contains}\n\n"
            f"AI System's answer: {answer}\n\n"
            f"Citations provided: {citations}"
        )

        try:
            result = await call_llm(
                prompt=prompt,
                model_tier=self.model_tier,
                system_prompt=JUDGE_SYSTEM_PROMPT,
                # deepseek-v4-pro doesn't support JSON mode — see llm_client.py.
                response_format={"type": "json_object"} if self.model_tier == "deepseek-v4-flash" else None,
                temperature=0.0,
            )
            payload = json.loads(result["content"])
            parsed = _JudgeSchema.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("judge.parse_failed", extra={"error": str(exc), "question_id": expected.id})
            return JudgeScore(1, 1, 1, 1, 1, f"Judge output could not be parsed: {exc}")
        except Exception as exc:  # noqa: BLE001 — a judge failure shouldn't crash the eval run
            logger.error("judge.llm_call_failed", extra={"error": str(exc), "question_id": expected.id})
            return JudgeScore(1, 1, 1, 1, 1, f"Judge LLM call failed: {exc}")

        return JudgeScore(
            accuracy=parsed.accuracy,
            citation_quality=parsed.citation_quality,
            completeness=parsed.completeness,
            grounding=parsed.grounding,
            circuit_awareness=parsed.circuit_awareness,
            explanation=parsed.explanation,
        )
