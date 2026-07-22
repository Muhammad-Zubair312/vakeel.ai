"""Small shared helpers for the Gemini-backed ingestion stages
(extractor.py, relationships.py)."""

from typing import Any


def response_text(content: Any) -> str:
    """ChatGoogleGenerativeAI usually returns a plain string, but some
    versions/paths return a list of content parts — normalize either shape
    into a single string before JSON-parsing it."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return str(content)
