"""Document upload and extraction orchestration."""

from __future__ import annotations

from pathlib import Path

from claimpaw.repositories.document_store import DocumentStore
from claimpaw.schemas.document import DocumentType, ExtractionResult, StoredDocument
from claimpaw.services.extraction import extract_document
from claimpaw.services.pdf_text import read_pdf_pages


def upload_pdf(
    *,
    owner_id: str,
    source_path: Path,
    document_type: DocumentType,
    pet_id: str | None = None,
    store: DocumentStore | None = None,
) -> StoredDocument:
    store = store or DocumentStore()
    return store.save_pdf(
        owner_id=owner_id,
        source_path=source_path,
        document_type=document_type,
        pet_id=pet_id,
        original_filename=source_path.name,
    )


def extract_stored_document(
    document_id: str,
    owner_id: str,
    store: DocumentStore | None = None,
) -> ExtractionResult:
    store = store or DocumentStore()
    document = store.get_document(document_id, owner_id)
    pages = read_pdf_pages(Path(document.storage_path), document.document_id, document.document_type.value)
    result = extract_document(document, pages)
    store.save_extraction(result)
    return result
