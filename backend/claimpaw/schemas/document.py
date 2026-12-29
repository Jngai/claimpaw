"""Uploaded document and extraction schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field

from claimpaw.schemas.common import Provenance, UncertaintyFlag
from claimpaw.schemas.invoice import Invoice
from claimpaw.schemas.policy import InsurancePolicy


class DocumentType(str, Enum):
    VETERINARY_INVOICE = "veterinary_invoice"
    INSURANCE_POLICY = "insurance_policy"
    MEDICAL_RECORD = "medical_record"
    EXPLANATION_OF_BENEFITS = "explanation_of_benefits"
    CLAIM_DECISION = "claim_decision"


class StoredDocument(BaseModel):
    document_id: str
    owner_id: str
    document_type: DocumentType
    original_filename: str
    content_type: str
    sha256: str
    byte_size: int
    page_count: int | None = None
    storage_path: str
    uploaded_at: datetime
    pet_id: str | None = None
    synthetic: bool = True


class PageText(BaseModel):
    page: int
    text: str
    provenance: Provenance


class ExtractedInvoiceFields(BaseModel):
    invoice_id: str | None = None
    pet_id: str | None = None
    pet_name: str | None = None
    clinic_name: str | None = None
    clinic_phone: str | None = None
    invoice_number: str | None = None
    date_of_service: date | None = None
    line_items: list[dict] = Field(default_factory=list)
    invoice_total: Decimal | None = None
    currency: str = "USD"


class ExtractedPolicyFields(BaseModel):
    policy_id: str | None = None
    pet_id: str | None = None
    insurer_name: str | None = None
    plan_name: str | None = None
    policy_number: str | None = None
    effective_date: date | None = None
    expiration_date: date | None = None
    annual_deductible: Decimal | None = None
    reimbursement_percentage: Decimal | None = None
    annual_coverage_limit: Decimal | None = None
    exclusions: list[str] = Field(default_factory=list)
    waiting_periods: list[str] = Field(default_factory=list)
    required_claim_documents: list[str] = Field(default_factory=list)


class ExtractedMedicalRecord(BaseModel):
    pet_name: str | None = None
    pet_id: str | None = None
    clinic_name: str | None = None
    date_of_service: date | None = None
    visit_reason: str | None = None
    documented_findings: list[str] = Field(default_factory=list)
    treatments_documented: list[str] = Field(default_factory=list)


class ExtractedEob(BaseModel):
    claim_number: str | None = None
    pet_name: str | None = None
    date_of_service: date | None = None
    billed_amount: Decimal | None = None
    allowed_amount: Decimal | None = None
    paid_amount: Decimal | None = None
    denial_reasons: list[str] = Field(default_factory=list)


class ExtractedClaimDecision(BaseModel):
    claim_number: str | None = None
    decision: str | None = None
    decision_date: date | None = None
    paid_amount: Decimal | None = None
    notes: str | None = None


class ExtractionResult(BaseModel):
    document_id: str
    owner_id: str
    document_type: DocumentType
    extractor: str
    pages: list[PageText]
    structured: dict
    validated_invoice: Invoice | None = None
    validated_policy: InsurancePolicy | None = None
    uncertainty_flags: list[UncertaintyFlag] = Field(default_factory=list)
    untrusted_text: str
    extracted_at: datetime
