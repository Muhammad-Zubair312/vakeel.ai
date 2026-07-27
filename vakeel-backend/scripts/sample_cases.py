import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chromadb
from app.config import get_settings


async def main():
    settings = get_settings()
    client = await chromadb.AsyncHttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
    col = await client.get_collection("immigration_legal_corpus")
    
    # Get a few chunks from specific cases
    sample = await col.get(limit=15, include=["documents", "metadatas"])
    
    cases = {}
    for doc, meta in zip(sample["documents"], sample["metadatas"]):
        title = meta.get("title")
        if title not in cases:
            parent = meta.get("parent_text") or doc
            cases[title] = parent[:1000]
            print(f"\n=== Case: {title} ===")
            print(cases[title])

asyncio.run(main())
