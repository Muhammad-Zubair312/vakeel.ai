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
    
    print("\n\n=== Test query: 'Matter of E-A-R-M' ===")
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
    ef = DefaultEmbeddingFunction()
    query_emb = ef(["Matter of B-Z-R-"])
    results = await col.query(query_embeddings=query_emb, n_results=5, include=["documents", "metadatas", "distances"])
    docs = results["documents"][0]
    metas = results["metadatas"][0]
    dists = results["distances"][0]
    for i, (doc, meta, dist) in enumerate(zip(docs, metas, dists)):
        parent = meta.get("parent_text") or doc
        print(f"\n  [{i+1}] title={meta.get('title')}  relevance={1-dist:.2f}")
        print(f"       doc_type={meta.get('doc_type')}")
        print(f"       parent length={len(parent)}")
        print(f"       retrieved text: {parent[:400]!r} ...")

asyncio.run(main())
