"""Local PDF text extraction with page provenance."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from claimpaw.schemas.common import Provenance
from claimpaw.schemas.document import PageText


class InvalidPdfError(ValueError):
    """Raised when a file is not a readable PDF."""


def read_pdf_pages(path: Path, document_id: str, document_type: str) -> list[PageText]:
    header = path.read_bytes()[:5]
    if header != b"%PDF-":
        raise InvalidPdfError("File is not a PDF.")
    try:
        reader = PdfReader(str(path))
    except Exception as exc:  # pypdf raises various parse errors
        raise InvalidPdfError(f"PDF could not be read: {exc}") from exc

    pages: list[PageText] = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append(
            PageText(
                page=index,
                text=text,
                provenance=Provenance(
                    document_id=document_id,
                    document_type=document_type,
                    source_path=str(path),
                    page=index,
                    excerpt=text[:240] or None,
                ),
            )
        )
    if not pages:
        raise InvalidPdfError("PDF contains no pages.")
    return pages
