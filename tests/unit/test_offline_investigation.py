from __future__ import annotations

from pathlib import Path

from claimpaw.agents.investigator import run_offline_investigation
from claimpaw.repositories.document_store import DocumentStore
from claimpaw.repositories.sample_store import SampleStore
from claimpaw.repositories.workflow_store import WorkflowStore
from claimpaw.services.claims import identify_missing_documents


OWNER = "owner-alex-rivera"


def test_offline_investigation_completes_required_workflow(tmp_path: Path) -> None:
    result = run_offline_investigation(
        "INV-MAPLE-WELLNESS-001",
        OWNER,
        document_store=DocumentStore(root=tmp_path / "documents"),
        workflow_store=WorkflowStore(root=tmp_path / "workflows"),
    )
    tool_names = [step.tool_name for step in result.steps]
    assert tool_names == [
        "extract_invoice_details",
        "get_pet_profile",
        "get_insurance_policy",
        "get_claim_history",
        "search_policy_documents",
        "calculate_estimated_reimbursement",
        "identify_missing_documents",
        "generate_claim_package",
        "request_human_approval",
    ]
    assert result.claim_package is not None
    assert result.approval_request["submitted_to_insurer"] is False
    reimbursement = result.reimbursement
    estimated = (
        reimbursement.estimated_reimbursement
        if hasattr(reimbursement, "estimated_reimbursement")
        else reimbursement["estimated_reimbursement"]
    )
    assert str(estimated) == "64.00"
    missing_types = {
        item.document_type if hasattr(item, "document_type") else item["document_type"]
        for item in result.missing_documents
    }
    assert "medical_record" in missing_types


def test_duplicate_invoice_is_flagged() -> None:
    store = SampleStore()
    invoice = store.get_invoice("INV-PIXEL-DUP-003", OWNER)
    policy = store.get_policy("POL-PIXEL-BASIC", OWNER)
    missing = identify_missing_documents(invoice, policy, store, OWNER)
    assert any(item.document_type == "duplicate_claim_review" for item in missing)


def test_offline_investigation_rejects_other_owners_invoice(tmp_path: Path) -> None:
    result = run_offline_investigation(
        "INV-NORI-EXAM-001",
        OWNER,
        document_store=DocumentStore(root=tmp_path / "documents"),
        workflow_store=WorkflowStore(root=tmp_path / "workflows"),
    )
    assert result.steps[0].status == "failed"
    assert result.claim_package is None
