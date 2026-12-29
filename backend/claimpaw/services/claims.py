"""Claim package assembly and missing-document checks."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from claimpaw.repositories.document_store import DocumentStore
from claimpaw.repositories.sample_store import SampleStore
from claimpaw.schemas.claim import ClaimPackage, ClaimPackageLine, MissingDocument
from claimpaw.schemas.common import Citation
from claimpaw.schemas.document import DocumentType
from claimpaw.schemas.invoice import Invoice
from claimpaw.schemas.pet import PetProfile
from claimpaw.schemas.policy import InsurancePolicy
from claimpaw.schemas.reimbursement import LineDecision, ReimbursementResult
from claimpaw.services.reimbursement import calculate_estimated_reimbursement


def _uploaded_types_for_pet(
    document_store: DocumentStore | None,
    owner_id: str,
    pet_id: str,
) -> set[str]:
    if document_store is None:
        return set()
    types: set[str] = set()
    for document in document_store.list_documents(owner_id):
        if document.pet_id == pet_id:
            types.add(document.document_type.value)
    return types


def identify_missing_documents(
    invoice: Invoice,
    policy: InsurancePolicy,
    store: SampleStore,
    owner_id: str,
    document_store: DocumentStore | None = None,
) -> list[MissingDocument]:
    missing: list[MissingDocument] = []
    history = store.get_claim_history(policy.pet_id, owner_id)
    duplicate = [
        claim
        for claim in history
        if claim.invoice_id == invoice.invoice_id or claim.invoice_number == invoice.invoice_number
    ]
    if duplicate:
        missing.append(
            MissingDocument(
                document_type="duplicate_claim_review",
                reason="A previous claim already references this invoice. Owner review is required before preparing a new package.",
                required=True,
            )
        )

    uploaded = _uploaded_types_for_pet(document_store, owner_id, policy.pet_id)
    available = {
        "veterinary_invoice": True,
        "insurance_policy": True,
        "itemized_invoice": bool(invoice.line_items)
        or DocumentType.VETERINARY_INVOICE.value in uploaded,
        "medical_record": DocumentType.MEDICAL_RECORD.value in uploaded,
        "explanation_of_benefits": DocumentType.EXPLANATION_OF_BENEFITS.value in uploaded,
    }
    for required in policy.required_claim_documents:
        if not available.get(required, False):
            missing.append(
                MissingDocument(
                    document_type=required,
                    reason=f"Policy lists {required} as required for claim submission, and it is not in the current package.",
                    required=True,
                )
            )
    if invoice.uncertainty_flags:
        missing.append(
            MissingDocument(
                document_type="invoice_clarification",
                reason="Invoice extraction contains missing or inconsistent fields.",
                required=True,
            )
        )
    return missing


def generate_claim_package(
    pet: PetProfile,
    policy: InsurancePolicy,
    invoice: Invoice,
    store: SampleStore,
    owner_id: str,
    reimbursement: ReimbursementResult | None = None,
    document_store: DocumentStore | None = None,
) -> ClaimPackage:
    reimbursement = reimbursement or calculate_estimated_reimbursement(invoice, policy)
    missing = identify_missing_documents(
        invoice, policy, store, owner_id, document_store=document_store
    )
    lines = [
        ClaimPackageLine(
            line_id=item.line_id,
            description=item.description,
            amount=item.amount,
            decision=item.decision.value,
            reason=item.reason,
            citations=item.citations,
        )
        for item in reimbursement.line_assessments
    ]
    citations: list[Citation] = []
    for item in reimbursement.line_assessments:
        citations.extend(item.citations)

    unresolved = [flag.reason for flag in reimbursement.uncertainty_flags]
    if reimbursement.status.value == "indeterminate":
        unresolved.append("Reimbursement is indeterminate until missing or ambiguous values are resolved.")

    return ClaimPackage(
        package_id=f"pkg-{uuid4().hex[:10]}",
        owner_id=owner_id,
        pet_id=pet.pet_id,
        policy_id=policy.policy_id,
        invoice_id=invoice.invoice_id,
        generated_at=datetime.now(timezone.utc),
        pet_summary={
            "name": pet.name,
            "species": pet.species,
            "breed": pet.breed,
            "pet_id": pet.pet_id,
        },
        policy_summary={
            "insurer_name": policy.insurer_name,
            "plan_name": policy.plan_name,
            "policy_number": policy.policy_number,
            "annual_deductible": str(policy.annual_deductible) if policy.annual_deductible is not None else None,
            "reimbursement_percentage": str(policy.reimbursement_percentage)
            if policy.reimbursement_percentage is not None
            else None,
            "annual_coverage_limit": str(policy.annual_coverage_limit)
            if policy.annual_coverage_limit is not None
            else None,
        },
        visit_summary={
            "clinic_name": invoice.clinic_name,
            "date_of_service": invoice.date_of_service.isoformat(),
            "invoice_number": invoice.invoice_number,
            "invoice_total": str(invoice.invoice_total),
        },
        itemized_expenses=lines,
        potentially_eligible_expenses=[
            line for line in lines if line.decision == LineDecision.POTENTIALLY_ELIGIBLE.value
        ],
        potentially_excluded_expenses=[
            line for line in lines if line.decision == LineDecision.POTENTIALLY_EXCLUDED.value
        ],
        reimbursement=reimbursement,
        supporting_citations=citations,
        missing_documents=missing,
        unresolved_questions=unresolved,
    )
