"""Unit tests for app/ingestion/parser.py — pure text/HTML/PDF-to-
ParsedDocument normalization, no external services involved."""

import pytest

from app.ingestion.models import Opinion
from app.ingestion.parser import LegalDocumentParser

pytestmark = pytest.mark.unit


@pytest.fixture
def parser() -> LegalDocumentParser:
    return LegalDocumentParser()


def _opinion(**overrides) -> Opinion:
    defaults = dict(
        id=1001,
        case_name="Matter of Simeio Solutions, LLC",
        court="BIA",
        date_filed="2015-05-13",
        citation="26 I&N Dec. 542",
        absolute_url="/opinion/1001/matter-of-simeio/",
        download_url=None,
        plain_text="Held: an amended H-1B petition is required for a worksite change.",
    )
    defaults.update(overrides)
    return Opinion(**defaults)


def test_parse_courtlistener_opinion_bia_doc_type(parser: LegalDocumentParser) -> None:
    parsed = parser.parse_courtlistener_opinion(_opinion(court="BIA"))
    assert parsed.doc_type == "bia_decision"
    assert parsed.source_id == "courtlistener:1001"
    assert parsed.citation_string == "26 I&N Dec. 542"


def test_parse_courtlistener_opinion_circuit_doc_type(parser: LegalDocumentParser) -> None:
    parsed = parser.parse_courtlistener_opinion(_opinion(court="ca9"))
    assert parsed.doc_type == "circuit_opinion"


def test_parse_courtlistener_opinion_board_of_immigration_appeals_full_name(parser: LegalDocumentParser) -> None:
    parsed = parser.parse_courtlistener_opinion(_opinion(court="Board of Immigration Appeals"))
    assert parsed.doc_type == "bia_decision"


def test_parse_courtlistener_opinion_strips_html_in_plain_text(parser: LegalDocumentParser) -> None:
    opinion = _opinion(plain_text="<p>Held: <i>amended petition</i> required.</p>")
    parsed = parser.parse_courtlistener_opinion(opinion)
    assert "<" not in parsed.text
    assert "amended petition" in parsed.text


def test_parse_courtlistener_opinion_missing_case_name_falls_back(parser: LegalDocumentParser) -> None:
    parsed = parser.parse_courtlistener_opinion(_opinion(case_name=""))
    assert parsed.title == "Untitled Opinion"


def test_parse_courtlistener_opinion_finds_citation_in_text_when_missing_on_opinion(
    parser: LegalDocumentParser,
) -> None:
    opinion = _opinion(citation=None, plain_text="See 9 F.4th 123 for the controlling standard.")
    parsed = parser.parse_courtlistener_opinion(opinion)
    assert parsed.citation_string == "9 F.4th 123"


def test_parse_uscis_html_extracts_title_and_strips_nav(parser: LegalDocumentParser) -> None:
    html = """
    <html><body>
      <nav>Skip to content</nav>
      <main>
        <h1>Chapter 5 - Adjustment of Status</h1>
        <p>PM-602-0123: Applicants must meet continuous residence requirements.</p>
      </main>
      <footer>USCIS footer</footer>
    </body></html>
    """
    parsed = parser.parse_uscis_html(html, url="https://uscis.gov/policy-manual/chapter-5")

    assert parsed.title == "Chapter 5 - Adjustment of Status"
    assert "continuous residence" in parsed.text
    assert "USCIS footer" not in parsed.text
    assert "Skip to content" not in parsed.text
    assert parsed.citation_string == "PM-602-0123"
    assert parsed.doc_type == "uscis_policy"
    assert parsed.source_id == "uscis:https://uscis.gov/policy-manual/chapter-5"


def test_parse_uscis_html_falls_back_to_title_tag(parser: LegalDocumentParser) -> None:
    html = "<html><head><title>Policy Manual Home</title></head><body><p>No h1 here.</p></body></html>"
    parsed = parser.parse_uscis_html(html)
    assert parsed.title == "Policy Manual Home"


def test_parse_pdf_extracts_text_and_page_count(parser: LegalDocumentParser, tmp_path) -> None:
    fitz = pytest.importorskip("fitz")
    pdf_path = tmp_path / "sample.pdf"

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Held: 579 U.S. 234 controls this issue.")
    doc.save(str(pdf_path))
    doc.close()

    parsed = parser.parse_pdf(str(pdf_path))

    assert "579 U.S. 234" in parsed.text
    assert parsed.citation_string == "579 U.S. 234"
    assert parsed.source_id == f"pdf:{pdf_path}"
    assert parsed.metadata["page_count"] == 1
