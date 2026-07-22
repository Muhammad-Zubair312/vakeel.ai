"""Legal-aware recursive chunker used before entity extraction + embedding.

Splits on legal section markers before falling back to generic whitespace
boundaries, and makes a best-effort repair pass so a chunk boundary never
lands in the middle of a citation like "26 I&N Dec. 542".
"""

import re
from typing import List

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.ingestion.models import Chunk

# Ordered from "prefer splitting here" to "last resort". Legal opinions use
# these as natural section boundaries, so splitting on them keeps a holding
# or syllabus intact rather than cutting it in half.
_LEGAL_SEPARATORS = [
    "\n\nHeld:",
    "\n\nSyllabus:",
    "\n§",
    "\n\n",
    "\n",
    " ",
    "",
]

# A citation left dangling at the very end of a chunk, e.g. "...see 26 I&N".
_DANGLING_CITATION_PATTERN = re.compile(r"(\d+\s+(?:I&N\s+Dec\.?|F\.\d?[a-z]*|U\.S\.)\s*)$")
_LEADING_NUMBER_PATTERN = re.compile(r"^(\d+)")


class LegalDocumentChunker:
    """Recursive, citation-aware text splitter."""

    def chunk(self, text: str, chunk_size: int = 512, overlap: int = 50) -> List[Chunk]:
        if not text:
            return []

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=overlap,
            separators=_LEGAL_SEPARATORS,
            length_function=len,
        )
        raw_chunks = splitter.split_text(text)

        chunks: List[Chunk] = []
        cursor = 0

        for index, raw_chunk in enumerate(raw_chunks):
            repaired = self._repair_dangling_citation(raw_chunk, raw_chunks, index)

            start_char = text.find(raw_chunk, max(cursor - overlap, 0))
            if start_char == -1:
                start_char = cursor
            end_char = start_char + len(raw_chunk)
            cursor = end_char

            chunks.append(
                Chunk(text=repaired, index=index, start_char=start_char, end_char=end_char, metadata={})
            )

        return chunks

    @staticmethod
    def _repair_dangling_citation(chunk_text: str, all_chunks: List[str], index: int) -> str:
        """Best-effort fix: if a chunk ends mid-citation, pull the citation's
        numeric tail in from the start of the next chunk rather than leaving
        a truncated, unusable citation. Introduces a few bytes of duplication
        with the next chunk, which `overlap` already expects."""
        if index + 1 >= len(all_chunks):
            return chunk_text

        if not _DANGLING_CITATION_PATTERN.search(chunk_text):
            return chunk_text

        head_match = _LEADING_NUMBER_PATTERN.match(all_chunks[index + 1])
        if not head_match:
            return chunk_text

        return chunk_text + head_match.group(1)
