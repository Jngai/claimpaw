"""Local owner-isolated document store. Phase 6 can replace this with S3."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from claimpaw.config import document_store_dir, max_upload_bytes
from claimpaw.schemas.document import DocumentType, ExtractionResult, StoredDocument
from claimpaw.security.authz import require_owner
from claimpaw.services.pdf_text import InvalidPdfError, read_pdf_pages


SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


class DocumentStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or document_store_dir()
        self.root.mkdir(parents=True, exist_ok=True)

    def _owner_dir(self, owner_id: str) -> Path:
        path = self.root / owner_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _document_dir(self, owner_id: str, document_id: str) -> Path:
        return self._owner_dir(owner_id) / document_id

    def save_pdf(
        self,
        *,
        owner_id: str,
        source_path: Path,
        document_type: DocumentType,
        pet_id: str | None = None,
        original_filename: str | None = None,
    ) -> StoredDocument:
        data = source_path.read_bytes()
        if len(data) > max_upload_bytes():
            raise ValueError("Upload exceeds the maximum allowed size.")
        if data[:5] != b"%PDF-":
            raise InvalidPdfError("Only PDF uploads are accepted.")

        document_id = f"DOC-{uuid4().hex[:12]}"
        dest_dir = self._document_dir(owner_id, document_id)
        dest_dir.mkdir(parents=True, exist_ok=True)
        filename = SAFE_NAME.sub("_", original_filename or source_path.name)
        pdf_path = dest_dir / "original.pdf"
        pdf_path.write_bytes(data)
        pages = read_pdf_pages(pdf_path, document_id, document_type.value)
        record = StoredDocument(
            document_id=document_id,
            owner_id=owner_id,
            document_type=document_type,
            original_filename=filename,
            content_type="application/pdf",
            sha256=hashlib.sha256(data).hexdigest(),
            byte_size=len(data),
            page_count=len(pages),
            storage_path=str(pdf_path),
            uploaded_at=datetime.now(timezone.utc),
            pet_id=pet_id,
        )
        (dest_dir / "metadata.json").write_text(record.model_dump_json(indent=2), encoding="utf-8")
        return record

    def list_documents(self, owner_id: str) -> list[StoredDocument]:
        owner_dir = self.root / owner_id
        if not owner_dir.exists():
            return []
        records: list[StoredDocument] = []
        for metadata in owner_dir.glob("*/metadata.json"):
            records.append(StoredDocument.model_validate_json(metadata.read_text(encoding="utf-8")))
        return sorted(records, key=lambda item: item.uploaded_at)

    def get_document(self, document_id: str, owner_id: str) -> StoredDocument:
        for record in self._all_metadata():
            if record.document_id == document_id:
                require_owner(record.owner_id, owner_id, f"document {document_id}")
                return record
        raise FileNotFoundError(f"Document {document_id} was not found.")

    def pdf_path(self, document_id: str, owner_id: str) -> Path:
        record = self.get_document(document_id, owner_id)
        return Path(record.storage_path)

    def save_extraction(self, result: ExtractionResult) -> None:
        dest = self._document_dir(result.owner_id, result.document_id) / "extraction.json"
        dest.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    def get_extraction(self, document_id: str, owner_id: str) -> ExtractionResult:
        self.get_document(document_id, owner_id)
        path = self._document_dir(owner_id, document_id) / "extraction.json"
        if not path.exists():
            raise FileNotFoundError(f"No extraction exists for {document_id}.")
        return ExtractionResult.model_validate_json(path.read_text(encoding="utf-8"))

    def find_extracted_invoice(self, invoice_id: str, owner_id: str):
        owner_dir = self.root / owner_id
        if not owner_dir.exists():
            return None
        for extraction_path in owner_dir.glob("*/extraction.json"):
            result = ExtractionResult.model_validate_json(extraction_path.read_text(encoding="utf-8"))
            invoice = result.validated_invoice
            if invoice and invoice.invoice_id == invoice_id:
                require_owner(invoice.owner_id, owner_id, f"invoice {invoice_id}")
                return invoice
        return None

    def _all_metadata(self) -> list[StoredDocument]:
        records: list[StoredDocument] = []
        if not self.root.exists():
            return records
        for metadata in self.root.glob("*/*/metadata.json"):
            records.append(StoredDocument.model_validate_json(metadata.read_text(encoding="utf-8")))
        return records
