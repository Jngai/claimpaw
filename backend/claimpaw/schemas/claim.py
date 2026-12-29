"""Claim history, package, and investigation schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field

from claimpaw.schemas.common import Citation, UncertaintyFlag
from claimpaw.schemas.reimbursement import LineItemAssessment, ReimbursementResult


class ClaimStatus(str, Enum):
    DRAFT = "draft"
    PENDING_OWNER_REVIEW = "pending_owner_review"
    APPROVED_FOR_OWNER_SUBMISSION = "approved_for_owner_submission"
    REJECTED_BY_OWNER = "rejected_by_owner"
    PREVIOUSLY_SUBMITTED = "previously_submitted"


class ClaimHistoryItem(BaseModel):
    claim_id: str
    owner_id: str
    pet_id: str
    policy_id: str
    invoice_id: str | None = None
    invoice_number: str | None = None
    date_of_service: date | None = None
    claimed_amount: Decimal | None = None
    status: ClaimStatus
    notes: str | None = None


class MissingDocument(BaseModel):
    document_type: str
    reason: str
    required: bool = True


class ClaimPackageLine(BaseModel):
    line_id: str
    description: str
    amount: Decimal
    decision: str
    reason: str
    citations: list[Citation] = Field(default_factory=list)


class ClaimPackage(BaseModel):
    package_id: str
    owner_id: str
    pet_id: str
    policy_id: str
    invoice_id: str
    generated_at: datetime
    pet_summary: dict
    policy_summary: dict
    visit_summary: dict
    itemized_expenses: list[ClaimPackageLine]
    potentially_eligible_expenses: list[ClaimPackageLine]
    potentially_excluded_expenses: list[ClaimPackageLine]
    reimbursement: ReimbursementResult
    supporting_citations: list[Citation] = Field(default_factory=list)
    missing_documents: list[MissingDocument] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    owner_review_status: ClaimStatus = ClaimStatus.PENDING_OWNER_REVIEW
    disclaimer: str = (
        "ClaimPaw prepares a claim package for owner review. It does not submit claims, "
        "diagnose conditions, or guarantee reimbursement."
    )


class InvestigationStep(BaseModel):
    step: str
    status: str
    detail: str
    tool_name: str | None = None


class InvestigationResult(BaseModel):
    investigation_id: str
    owner_id: str
    invoice_id: str
    mode: str
    steps: list[InvestigationStep] = Field(default_factory=list)
    claim_package: ClaimPackage | None = None
    reimbursement: ReimbursementResult | None = None
    missing_documents: list[MissingDocument] = Field(default_factory=list)
    approval_request: dict | None = None
    model_summary: str | None = None
    uncertainty_flags: list[UncertaintyFlag] = Field(default_factory=list)
    tool_trace: list[dict] = Field(default_factory=list)
