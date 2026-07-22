"""Unit tests for LegalDocumentChunker (app/ingestion/chunker.py)."""

import pytest

from app.ingestion.chunker import LegalDocumentChunker

pytestmark = pytest.mark.unit


@pytest.fixture
def chunker() -> LegalDocumentChunker:
    return LegalDocumentChunker()


def test_empty_text_returns_no_chunks(chunker: LegalDocumentChunker) -> None:
    assert chunker.chunk("") == []


def test_short_text_returns_single_chunk(chunker: LegalDocumentChunker) -> None:
    text = "This is a short legal holding."
    chunks = chunker.chunk(text, chunk_size=512, overlap=50)
    assert len(chunks) == 1
    assert chunks[0].text == text
    assert chunks[0].index == 0


def test_chunks_respect_approximate_size(chunker: LegalDocumentChunker) -> None:
    text = ("This paragraph discusses H-1B portability under AC21. " * 100).strip()
    chunks = chunker.chunk(text, chunk_size=200, overlap=20)

    assert len(chunks) > 1
    # RecursiveCharacterTextSplitter can slightly exceed chunk_size when no
    # separator falls near the boundary — allow generous headroom rather
    # than asserting an exact ceiling.
    assert all(len(c.text) <= 400 for c in chunks)


def test_chunks_are_indexed_sequentially(chunker: LegalDocumentChunker) -> None:
    text = ("Paragraph about asylum eligibility. " * 50).strip()
    chunks = chunker.chunk(text, chunk_size=150, overlap=20)
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_legal_separator_held_creates_a_boundary(chunker: LegalDocumentChunker) -> None:
    text = (
        "Matter of Simeio Solutions, LLC" + " filler " * 40
        + "\n\nHeld: An amended H-1B petition is required for a worksite change."
    )
    chunks = chunker.chunk(text, chunk_size=100, overlap=10)
    # The "Held:" section should not be split mid-sentence away from its
    # own boundary marker — it should start its own chunk.
    assert any(c.text.lstrip().startswith("Held:") for c in chunks)


def test_dangling_citation_is_repaired_across_chunk_boundary(chunker: LegalDocumentChunker) -> None:
    # Construct text where a naive split would land right after "26 I&N"
    # and cut off "Dec. 542" — the chunker's _repair_dangling_citation
    # should pull the citation's numeric tail across the boundary.
    filler = "word " * 40
    text = f"{filler}the controlling case is 26 I&N Dec. 542, which held that portability applies."
    chunks = chunker.chunk(text, chunk_size=len(filler) + 24, overlap=0)

    assert len(chunks) >= 2
    # No chunk should end with a truncated citation stub like "26 I&N" with
    # no trailing digits.
    for chunk in chunks[:-1]:
        assert not chunk.text.rstrip().endswith("I&N")


def test_start_and_end_char_offsets_are_populated(chunker: LegalDocumentChunker) -> None:
    text = ("Sentence about removal proceedings. " * 30).strip()
    chunks = chunker.chunk(text, chunk_size=100, overlap=10)
    for c in chunks:
        assert c.start_char >= 0
        assert c.end_char > c.start_char
