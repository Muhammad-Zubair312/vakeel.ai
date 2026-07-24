"""Lightweight embedding wrapper using ChromaDB's built-in ONNX embedding
function (all-MiniLM-L6-v2). Runs on onnxruntime — no PyTorch needed.

Exposes the same async interface as LangChain embeddings so the ingestion
pipeline and agent retriever can use it as a drop-in replacement."""

from typing import List

from chromadb.utils.embedding_functions import DefaultEmbeddingFunction


class OnnxEmbeddings:
    """Wraps ChromaDB's default ONNX-based embedding function with the
    async interface expected by the ingestion pipeline and agent tools."""

    def __init__(self) -> None:
        self._ef = DefaultEmbeddingFunction()

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._ef(texts)

    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        return self.embed_documents(texts)

    def embed_query(self, text: str) -> List[float]:
        return self._ef([text])[0]

    async def aembed_query(self, text: str) -> List[float]:
        return self.embed_query(text)
