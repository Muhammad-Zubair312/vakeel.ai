"""Debug script: check what's actually in ChromaDB and run a test retrieval."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chromadb
from app.config import get_settings


async def main():
    settings = get_settings()
    client = await chromadb.AsyncHttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)

    # List collections
    col_names = await client.list_collections()
    print(f"\n=== Collections ({len(col_names)}) ===")
    for name in col_names:
        print(f"  {name}")

    if not col_names:
        print("NO COLLECTIONS FOUND! Database is empty.")
        return

    col = await client.get_collection("immigration_legal_corpus")
    count = await col.count()
    print(f"\n=== Collection 'immigration_legal_corpus': {count} documents ===")

    # Sample a few documents
    sample = await col.get(limit=3, include=["documents", "metadatas"])
    print("\n=== Sample stored chunks ===")
    for i, (doc, meta) in enumerate(zip(sample["documents"], sample["metadatas"])):
        print(f"\n--- Chunk {i+1} ---")
        print(f"  Title:    {meta.get('title')}")
        print(f"  doc_type: {meta.get('doc_type')}")
        print(f"  parent_id: {meta.get('parent_id', 'NONE')}")
        parent_text = meta.get('parent_text', '')
        print(f"  parent_text length: {len(parent_text)} chars")
        print(f"  child text ({len(doc)} chars): {doc[:200]!r}")
        if parent_text:
            print(f"  parent_text preview: {parent_text[:300]!r}")

    # Test query
    print("\n\n=== Test query: 'CAT protection legal standard N-N-B' ===")
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
    ef = DefaultEmbeddingFunction()
    query_emb = ef(["What is the legal standard for CAT protection BIA Matter of N-N-B"])
    results = await col.query(query_embeddings=query_emb, n_results=5, include=["documents", "metadatas", "distances"])
    docs = results["documents"][0]
    metas = results["metadatas"][0]
    dists = results["distances"][0]
    for i, (doc, meta, dist) in enumerate(zip(docs, metas, dists)):
        parent = meta.get("parent_text") or doc
        print(f"\n  [{i+1}] title={meta.get('title')}  relevance={1-dist:.2f}")
        print(f"       doc_type={meta.get('doc_type')}")
        print(f"       retrieved text: {parent[:300]!r}")


asyncio.run(main())
