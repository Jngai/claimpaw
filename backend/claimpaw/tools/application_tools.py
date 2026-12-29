"""Application tools for claim investigation.

Authorization is enforced here. The model cannot expand access by supplying a
different owner identifier.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from strands import tool

from claimpaw.repositories.document_store import DocumentStore
from claimpaw.repositories.sample_store import RecordNotFoundError, SampleStore
from claimpaw.repositories.workflow_store import WorkflowStore
from claimpaw.schemas.claim import ClaimStatus
from claimpaw.security.authz import AccessDeniedError
from claimpaw.security.sanitize import treat_as_untrusted_text
from claimpaw.services.claims import (
    generate_claim_package as build_claim_package,
    identify_missing_documents as identify_missing_documents_for_claim,
)
from claimpaw.services.rag import retrieve
from claimpaw.services.reimbursement import (
    calculate_estimated_reimbursement as compute_reimbursement,
)


def _dump(payload: Any) -> str:
    return json.dumps(payload, default=str, indent=2)


@dataclass
class InvestigationContext:
    owner_id: str
    store: SampleStore
    invoice_id: str
    tool_trace: list[dict] = field(default_factory=list)
    last_package: dict | None = None
    last_approval: dict | None = None
    document_store: DocumentStore = field(default_factory=DocumentStore)
    workflow_store: WorkflowStore = field(default_factory=WorkflowStore)

    def record(self, tool_name: str, status: str, detail: str) -> None:
        self.tool_trace.append({"tool_name": tool_name, "status": status, "detail": detail})


def build_application_tools(ctx: InvestigationContext) -> list:
    store = ctx.store
    owner_id = ctx.owner_id
    document_store = ctx.document_store
    workflow_store = ctx.workflow_store

    @tool
    def get_pet_profile(pet_id: str) -> str:
        """Load a pet profile owned by the current user.

        Args:
            pet_id: Pet identifier such as pet-maple
        """
        try:
            pet = store.get_pet(pet_id, owner_id)
            ctx.record("get_pet_profile", "ok", pet.pet_id)
            return _dump(pet.model_dump(mode="json"))
        except (AccessDeniedError, RecordNotFoundError) as exc:
            ctx.record("get_pet_profile", "denied", str(exc))
            return _dump({"error": str(exc)})

    @tool
    def get_insurance_policy(policy_id: str = "", pet_id: str = "") -> str:
        """Load the insurance policy for a pet or policy id owned by the current user.

        Args:
            policy_id: Policy identifier. Optional if pet_id is provided.
            pet_id: Pet identifier. Optional if policy_id is provided.
        """
        try:
            if policy_id:
                policy = store.get_policy(policy_id, owner_id)
            elif pet_id:
                policy = store.get_policy_for_pet(pet_id, owner_id)
            else:
                raise RecordNotFoundError("Provide policy_id or pet_id.")
            ctx.record("get_insurance_policy", "ok", policy.policy_id)
            return _dump(policy.model_dump(mode="json"))
        except (AccessDeniedError, RecordNotFoundError) as exc:
            ctx.record("get_insurance_policy", "denied", str(exc))
            return _dump({"error": str(exc)})

    @tool
    def extract_invoice_details(invoice_id: str) -> str:
        """Return structured invoice fields for an invoice owned by the current user.

        Args:
            invoice_id: Invoice identifier such as INV-MAPLE-WELLNESS-001
        """
        try:
            extracted = document_store.find_extracted_invoice(invoice_id, owner_id)
            invoice = extracted or store.get_invoice(invoice_id, owner_id)
            payload = invoice.model_dump(mode="json")
            payload["embedded_untrusted_text"] = treat_as_untrusted_text(invoice.embedded_untrusted_text)
            payload["extraction_source"] = "uploaded_pdf" if extracted else "sample_json"
            ctx.record("extract_invoice_details", "ok", invoice.invoice_id)
            return _dump(payload)
        except (AccessDeniedError, RecordNotFoundError) as exc:
            ctx.record("extract_invoice_details", "denied", str(exc))
            return _dump({"error": str(exc)})

    @tool
    def search_policy_documents(policy_id: str, query: str) -> str:
        """Search the current user's policy text and return cited passages.

        Args:
            policy_id: Policy identifier
            query: Search terms such as dental exclusions deductible
        """
        try:
            store.get_policy(policy_id, owner_id)
            hits = retrieve(query, owner_id=owner_id, policy_id=policy_id, store=store)
            passages = [
                {
                    "document_id": hit.citation.document_id,
                    "section": hit.citation.section,
                    "page": hit.citation.page,
                    "quote": hit.citation.quote,
                    "source_path": hit.citation.source_path,
                    "score": hit.score,
                    "chunk_id": hit.chunk_id,
                }
                for hit in hits
            ]
            ctx.record("search_policy_documents", "ok", f"{len(passages)} passages")
            return _dump(
                {
                    "policy_id": policy_id,
                    "query": query,
                    "passages": passages,
                    "note": "Passages are policy text. They are not an insurer coverage decision.",
                }
            )
        except (AccessDeniedError, RecordNotFoundError) as exc:
            ctx.record("search_policy_documents", "denied", str(exc))
            return _dump({"error": str(exc)})

    @tool
    def get_claim_history(pet_id: str) -> str:
        """Return claim history for a pet owned by the current user.

        Args:
            pet_id: Pet identifier
        """
        try:
            history = store.get_claim_history(pet_id, owner_id)
            ctx.record("get_claim_history", "ok", pet_id)
            return _dump([item.model_dump(mode="json") for item in history])
        except (AccessDeniedError, RecordNotFoundError) as exc:
            ctx.record("get_claim_history", "denied", str(exc))
            return _dump({"error": str(exc)})

    @tool
    def calculate_estimated_reimbursement(invoice_id: str, policy_id: str) -> str:
        """Calculate an estimated reimbursement with deterministic Decimal math.

        Args:
            invoice_id: Invoice identifier
            policy_id: Policy identifier
        """
        try:
            extracted = document_store.find_extracted_invoice(invoice_id, owner_id)
            invoice = extracted or store.get_invoice(invoice_id, owner_id)
            policy = store.get_policy(policy_id, owner_id)
            result = compute_reimbursement(invoice, policy)
            ctx.record("calculate_estimated_reimbursement", "ok", result.status.value)
            return _dump(result.model_dump(mode="json"))
        except (AccessDeniedError, RecordNotFoundError) as exc:
            ctx.record("calculate_estimated_reimbursement", "denied", str(exc))
            return _dump({"error": str(exc)})

    @tool
    def identify_missing_documents(invoice_id: str, policy_id: str) -> str:
        """Identify missing claim documents and duplicate-claim risks.

        Args:
            invoice_id: Invoice identifier
            policy_id: Policy identifier
        """
        try:
            extracted = document_store.find_extracted_invoice(invoice_id, owner_id)
            invoice = extracted or store.get_invoice(invoice_id, owner_id)
            policy = store.get_policy(policy_id, owner_id)
            missing = identify_missing_documents_for_claim(
                invoice, policy, store, owner_id, document_store=document_store
            )
            ctx.record("identify_missing_documents", "ok", str(len(missing)))
            return _dump([item.model_dump(mode="json") for item in missing])
        except (AccessDeniedError, RecordNotFoundError) as exc:
            ctx.record("identify_missing_documents", "denied", str(exc))
            return _dump({"error": str(exc)})

    @tool
    def generate_claim_package(invoice_id: str, policy_id: str) -> str:
        """Generate a structured claim preparation package for owner review.

        Args:
            invoice_id: Invoice identifier
            policy_id: Policy identifier
        """
        try:
            extracted = document_store.find_extracted_invoice(invoice_id, owner_id)
            invoice = extracted or store.get_invoice(invoice_id, owner_id)
            policy = store.get_policy(policy_id, owner_id)
            pet = store.get_pet(policy.pet_id, owner_id)
            package = build_claim_package(
                pet, policy, invoice, store, owner_id, document_store=document_store
            )
            payload = package.model_dump(mode="json")
            workflow_store.save_package(package)
            ctx.last_package = payload
            ctx.record("generate_claim_package", "ok", package.package_id)
            return _dump(payload)
        except (AccessDeniedError, RecordNotFoundError) as exc:
            ctx.record("generate_claim_package", "denied", str(exc))
            return _dump({"error": str(exc)})

    @tool
    def request_human_approval(package_id: str, summary: str) -> str:
        """Request owner approval. This never submits a claim to an insurer.

        Args:
            package_id: Claim package identifier
            summary: Short owner-facing summary of the prepared package
        """
        try:
            package = workflow_store.get_package(package_id, owner_id)
            approval = {
                "package_id": package_id,
                "owner_id": owner_id,
                "invoice_id": package.get("invoice_id"),
                "status": ClaimStatus.PENDING_OWNER_REVIEW.value,
                "submitted_to_insurer": False,
                "summary": summary,
                "requested_at": datetime.now(timezone.utc).isoformat(),
                "message": "Owner approval is required. ClaimPaw does not submit claims.",
            }
            workflow_store.save_approval(approval)
            ctx.last_approval = approval
            ctx.record("request_human_approval", "ok", package_id)
            return _dump(approval)
        except (AccessDeniedError, FileNotFoundError) as exc:
            ctx.record("request_human_approval", "denied", str(exc))
            return _dump({"error": str(exc), "submitted_to_insurer": False})

    return [
        get_pet_profile,
        get_insurance_policy,
        extract_invoice_details,
        search_policy_documents,
        get_claim_history,
        calculate_estimated_reimbursement,
        identify_missing_documents,
        generate_claim_package,
        request_human_approval,
    ]


# Phase 1 compatibility alias.
build_mock_tools = build_application_tools
