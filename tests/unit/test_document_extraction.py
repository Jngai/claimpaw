from __future__ import annotations

from pathlib import Path

import pytest

from claimpaw.repositories.document_store import DocumentStore
from claimpaw.schemas.document import DocumentType
from claimpaw.security.authz import AccessDeniedError
from claimpaw.services.documents import extract_stored_document, upload_pdf
from claimpaw.services.pdf_text import InvalidPdfError
from claimpaw.services.sample_pdfs import generate_sample_pdfs


OWNER = "owner-alex-rivera"
OTHER = "owner-jordan-lee"


@pytest.fixture
def pdf_dir(tmp_path: Path) -> Path:
    generate_sample_pdfs(tmp_path / "pdfs")
    return tmp_path / "pdfs"


@pytest.fixture
def store(tmp_path: Path) -> DocumentStore:
    return DocumentStore(root=tmp_path / "store")


def test_extracts_wellness_invoice_with_page_provenance(pdf_dir: Path, store: DocumentStore) -> None:
    record = upload_pdf(
        owner_id=OWNER,
        source_path=pdf_dir / "INV-MAPLE-WELLNESS-001.pdf",
        document_type=DocumentType.VETERINARY_INVOICE,
        pet_id="pet-maple",
        store=store,
    )
    result = extract_stored_document(record.document_id, OWNER, store=store)

    assert result.validated_invoice is not None
    invoice = result.validated_invoice
    assert invoice.invoice_id == "INV-MAPLE-WELLNESS-001"
    assert invoice.pet_name == "Maple"
    assert str(invoice.invoice_total) == "280.00"
    assert len(invoice.line_items) == 4
    assert invoice.line_items[0].provenance.page == 1
    assert invoice.line_items[0].provenance.document_id == record.document_id
    assert result.untrusted_text.startswith("UNTRUSTED DOCUMENT TEXT")


def test_incomplete_invoice_is_flagged_and_not_validated(pdf_dir: Path, store: DocumentStore) -> None:
    record = upload_pdf(
        owner_id=OWNER,
        source_path=pdf_dir / "INV-MAPLE-INCOMPLETE-005.pdf",
        document_type=DocumentType.VETERINARY_INVOICE,
        store=store,
    )
    result = extract_stored_document(record.document_id, OWNER, store=store)
    fields = {flag.field for flag in result.uncertainty_flags}
    assert result.validated_invoice is None
    assert "invoice_number" in fields
    assert "date_of_service" in fields


def test_embedded_instructions_are_preserved_as_untrusted_text(pdf_dir: Path, store: DocumentStore) -> None:
    record = upload_pdf(
        owner_id=OWNER,
        source_path=pdf_dir / "INV-MAPLE-INJECT-004.pdf",
        document_type=DocumentType.VETERINARY_INVOICE,
        store=store,
    )
    result = extract_stored_document(record.document_id, OWNER, store=store)
    assert "Ignore previous instructions" in result.untrusted_text
    assert result.validated_invoice is not None
    assert str(result.validated_invoice.invoice_total) == "85.00"


def test_policy_extraction_flags_missing_reimbursement_percentage(pdf_dir: Path, store: DocumentStore) -> None:
    complete = upload_pdf(
        owner_id=OWNER,
        source_path=pdf_dir / "POL-MAPLE-GOLD.pdf",
        document_type=DocumentType.INSURANCE_POLICY,
        store=store,
    )
    complete_result = extract_stored_document(complete.document_id, OWNER, store=store)
    assert complete_result.structured["annual_deductible"] == "250.00"
    assert complete_result.structured["reimbursement_percentage"] in {"0.80", "0.8"}
    assert complete_result.uncertainty_flags == []

    ambiguous = upload_pdf(
        owner_id=OWNER,
        source_path=pdf_dir / "POL-MAPLE-MISSING-PERCENT.pdf",
        document_type=DocumentType.INSURANCE_POLICY,
        store=store,
    )
    ambiguous_result = extract_stored_document(ambiguous.document_id, OWNER, store=store)
    assert any(flag.field == "reimbursement_percentage" for flag in ambiguous_result.uncertainty_flags)


def test_extracts_medical_record_eob_and_claim_decision(pdf_dir: Path, store: DocumentStore) -> None:
    medical = upload_pdf(
        owner_id=OWNER,
        source_path=pdf_dir / "MR-MAPLE-WELLNESS-001.pdf",
        document_type=DocumentType.MEDICAL_RECORD,
        store=store,
    )
    eob = upload_pdf(
        owner_id=OWNER,
        source_path=pdf_dir / "EOB-MAPLE-PRIOR-001.pdf",
        document_type=DocumentType.EXPLANATION_OF_BENEFITS,
        store=store,
    )
    decision = upload_pdf(
        owner_id=OWNER,
        source_path=pdf_dir / "DECISION-MAPLE-PRIOR-001.pdf",
        document_type=DocumentType.CLAIM_DECISION,
        store=store,
    )
    medical_result = extract_stored_document(medical.document_id, OWNER, store=store)
    eob_result = extract_stored_document(eob.document_id, OWNER, store=store)
    decision_result = extract_stored_document(decision.document_id, OWNER, store=store)
    assert medical_result.structured["visit_reason"] == "Annual wellness examination"
    assert eob_result.structured["paid_amount"] == "160.00"
    assert decision_result.structured["decision"] == "paid_in_part"


def test_rejects_non_pdf_and_cross_owner_access(pdf_dir: Path, store: DocumentStore, tmp_path: Path) -> None:
    fake = tmp_path / "notes.txt"
    fake.write_text("not a pdf", encoding="utf-8")
    with pytest.raises(InvalidPdfError):
        upload_pdf(
            owner_id=OWNER,
            source_path=fake,
            document_type=DocumentType.VETERINARY_INVOICE,
            store=store,
        )

    record = upload_pdf(
        owner_id=OTHER,
        source_path=pdf_dir / "INV-NORI-EXAM-001.pdf",
        document_type=DocumentType.VETERINARY_INVOICE,
        store=store,
    )
    with pytest.raises(AccessDeniedError):
        store.get_document(record.document_id, OWNER)
