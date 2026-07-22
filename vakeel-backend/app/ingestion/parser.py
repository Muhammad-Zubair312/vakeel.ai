"""Normalizes heterogeneous source documents (CourtListener JSON, PDFs on
disk, scraped USCIS Policy Manual HTML) into a uniform ParsedDocument that
the rest of the ingestion pipeline (chunker, extractor, relationship
detector) can consume without caring where the document came from."""

import logging
import re
from typing import List, Optional

import fitz  # PyMuPDF
import pdfplumber
from bs4 import BeautifulSoup

from app.ingestion.models import Opinion, ParsedDocument

logger = logging.getLogger("vakeel.ingestion.parser")

# Matches the citation formats we care about: "26 I&N Dec. 542", "9 F.4th 123",
# "9 F.3d 123", "579 U.S. 234".
_CITATION_PATTERN = re.compile(
    r"\d+\s+I&N\s+Dec\.\s*\d+|\d+\s+F\.\d[a-z]*\s+\d+|\d+\s+U\.S\.\s+\d+", re.IGNORECASE
)
_PM_NUMBER_PATTERN = re.compile(r"PM-\d{3}-\d+(?:\.\d+)?")
_TAG_PATTERN = re.compile(r"<[^>]+>")


class LegalDocumentParser:
    """Parses CourtListener opinions, local PDFs, and USCIS HTML into ParsedDocument."""

    def parse_courtlistener_opinion(self, opinion: Opinion) -> ParsedDocument:
        text = opinion.plain_text or ""
        if text and "<" in text and ">" in text:
            text = self._strip_html(text)

        title = opinion.case_name or "Untitled Opinion"
        citation = opinion.citation or self._find_citation(text) or self._find_citation(title)

        return ParsedDocument(
            title=title,
            court=opinion.court,
            date=opinion.date_filed,
            text=text.strip(),
            citation_string=citation,
            url=opinion.absolute_url,
            source_id=f"courtlistener:{opinion.id}",
            doc_type="bia_decision" if self._looks_like_bia(opinion) else "circuit_opinion",
            metadata={"is_precedential": opinion.is_precedential, "raw_court": opinion.court},
        )

    def parse_pdf(self, pdf_path: str, doc_type: str = "pdf") -> ParsedDocument:
        text_parts: List[str] = []
        title = pdf_path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]

        try:
            with fitz.open(pdf_path) as doc:
                metadata_title = (doc.metadata or {}).get("title")
                if metadata_title:
                    title = metadata_title
                for page in doc:
                    text_parts.append(page.get_text())
        except Exception as exc:  # noqa: BLE001
            logger.warning("parser.pymupdf_failed", extra={"path": pdf_path, "error": str(exc)})
            # pdfplumber handles some malformed/scanned PDFs PyMuPDF trips on.
            text_parts = []
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    text_parts.append(page.extract_text() or "")

        text = "\n".join(text_parts)
        citation = self._find_citation(text)

        return ParsedDocument(
            title=title,
            court=None,
            date=None,
            text=text.strip(),
            citation_string=citation,
            url=None,
            source_id=f"pdf:{pdf_path}",
            doc_type=doc_type,
            metadata={"path": pdf_path, "page_count": len(text_parts)},
        )

    def parse_uscis_html(self, html: str, url: Optional[str] = None) -> ParsedDocument:
        soup = BeautifulSoup(html, "lxml")

        # USCIS Policy Manual pages wrap the substantive text in <main> or a
        # role="main" landmark; fall back to the full document if neither exists.
        main = soup.find("main") or soup.find(attrs={"role": "main"}) or soup
        for tag in main.find_all(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        title_tag = soup.find("h1") or soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else "USCIS Policy Manual"

        text = main.get_text(separator="\n", strip=True)
        citation = self._find_citation(text) or self._find_pm_number(html)

        return ParsedDocument(
            title=title,
            court=None,
            date=None,
            text=text,
            citation_string=citation,
            url=url,
            source_id=f"uscis:{url or title}",
            doc_type="uscis_policy",
            metadata={},
        )

    # ------------------------------------------------------------------

    @staticmethod
    def _strip_html(html: str) -> str:
        try:
            return BeautifulSoup(html, "lxml").get_text(separator="\n", strip=True)
        except Exception:  # noqa: BLE001 — fall back to a crude tag strip
            return _TAG_PATTERN.sub(" ", html)

    @staticmethod
    def _find_citation(text: str) -> Optional[str]:
        if not text:
            return None
        match = _CITATION_PATTERN.search(text)
        return match.group(0) if match else None

    @staticmethod
    def _find_pm_number(html: str) -> Optional[str]:
        match = _PM_NUMBER_PATTERN.search(html)
        return match.group(0) if match else None

    @staticmethod
    def _looks_like_bia(opinion: Opinion) -> bool:
        court = (opinion.court or "").lower()
        return "bia" in court or "board of immigration" in court
