#!/usr/bin/env python
"""List the documents currently ingested into the vector store, so you can
pick a test question grounded in something that's actually there.

Usage:
    python scripts/list_ingested.py
"""

import asyncio
import sys
from pathlib import Path

import chromadb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402

_CHROMA_COLLECTION = "immigration_legal_corpus"


async def main() -> None:
    settings = get_settings()
    client = await chromadb.AsyncHttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
    collection = await client.get_or_create_collection(_CHROMA_COLLECTION)

    result = await collection.get(include=["metadatas"])
    metadatas = result.get("metadatas") or []

    # Group by source_id (unique per document, e.g. "courtlistener:9061779"),
    # NOT by title — a separate ingestion bug can make every title collapse
    # to the same placeholder, which would hide how many distinct documents
    # are actually here if we grouped by title instead.
    seen = {}
    for m in metadatas:
        source_id = m.get("source_id", "UNKNOWN_SOURCE")
        seen.setdefault(source_id, {"title": m.get("title"), "chunks": 0})
        seen[source_id]["chunks"] += 1

    print(f"\n{len(seen)} distinct documents, {len(metadatas)} total chunks in '{_CHROMA_COLLECTION}':\n")
    for source_id, info in seen.items():
        title = info["title"] or "(no title)"
        flag = "  <-- MISSING/BROKEN TITLE" if not info["title"] or info["title"] == "Unknown" else ""
        print(f"  - {title}  (source_id={source_id}, {info['chunks']} chunks){flag}")
    print()


if __name__ == "__main__":
    asyncio.run(main())