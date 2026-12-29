from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from claimpaw.agents.investigator import run_offline_investigation
from claimpaw.mcp_server import build_mcp_server
from claimpaw.repositories.document_store import DocumentStore
from claimpaw.repositories.sample_store import SampleStore
from claimpaw.repositories.workflow_store import WorkflowStore
from claimpaw.schemas.claim import ClaimStatus
from claimpaw.schemas.document import DocumentType
from claimpaw.security.authz import AccessDeniedError
from claimpaw.services.agentcore_gateway import GatewayDisabledError, gateway_mcp_url
from claimpaw.services.claims import identify_missing_documents
from claimpaw.services.documents import upload_pdf
from claimpaw.services.sample_pdfs import generate_sample_pdfs
from claimpaw.tools.application_tools import InvestigationContext, build_application_tools


OWNER = "owner-alex-rivera"
OTHER = "owner-jordan-lee"


@pytest.fixture
def pdf_dir(tmp_path: Path) -> Path:
    generate_sample_pdfs(tmp_path / "pdfs")
    return tmp_path / "pdfs"


def test_uploaded_medical_record_clears_missing_document_flag(pdf_dir: Path, tmp_path: Path) -> None:
    document_store = DocumentStore(root=tmp_path / "documents")
    upload_pdf(
        owner_id=OWNER,
        source_path=pdf_dir / "MR-MAPLE-WELLNESS-001.pdf",
        document_type=DocumentType.MEDICAL_RECORD,
        pet_id="pet-maple",
        store=document_store,
    )
    store = SampleStore()
    invoice = store.get_invoice("INV-MAPLE-WELLNESS-001", OWNER)
    policy = store.get_policy("POL-MAPLE-GOLD", OWNER)
    missing = identify_missing_documents(
        invoice, policy, store, OWNER, document_store=document_store
    )
    assert "medical_record" not in {item.document_type for item in missing}


def test_investigation_persists_package_and_pending_approval(tmp_path: Path) -> None:
    workflow_store = WorkflowStore(root=tmp_path / "workflows")
    result = run_offline_investigation(
        "INV-MAPLE-WELLNESS-001",
        OWNER,
        document_store=DocumentStore(root=tmp_path / "documents"),
        workflow_store=workflow_store,
    )
    package_id = result.claim_package.package_id
    stored = workflow_store.get_package(package_id, OWNER)
    approval = workflow_store.get_approval(package_id, OWNER)
    assert stored["owner_review_status"] == ClaimStatus.PENDING_OWNER_REVIEW.value
    assert approval["status"] == ClaimStatus.PENDING_OWNER_REVIEW.value
    assert approval["submitted_to_insurer"] is False


def test_owner_approval_never_submits_to_insurer(tmp_path: Path) -> None:
    workflow_store = WorkflowStore(root=tmp_path / "workflows")
    result = run_offline_investigation(
        "INV-MAPLE-WELLNESS-001",
        OWNER,
        document_store=DocumentStore(root=tmp_path / "documents"),
        workflow_store=workflow_store,
    )
    package_id = result.claim_package.package_id
    decision = workflow_store.decide(package_id, OWNER, approved=True, note="Looks complete.")
    package = workflow_store.get_package(package_id, OWNER)
    assert decision["submitted_to_insurer"] is False
    assert decision["status"] == ClaimStatus.APPROVED_FOR_OWNER_SUBMISSION.value
    assert package["owner_review_status"] == ClaimStatus.APPROVED_FOR_OWNER_SUBMISSION.value


def test_other_owner_cannot_approve_package(tmp_path: Path) -> None:
    workflow_store = WorkflowStore(root=tmp_path / "workflows")
    result = run_offline_investigation(
        "INV-MAPLE-WELLNESS-001",
        OWNER,
        document_store=DocumentStore(root=tmp_path / "documents"),
        workflow_store=workflow_store,
    )
    with pytest.raises(AccessDeniedError):
        workflow_store.decide(result.claim_package.package_id, OTHER, approved=True)


def test_mcp_server_lists_tools_and_denies_cross_owner_access(tmp_path: Path) -> None:
    server = build_mcp_server(
        owner_id=OWNER,
        document_store=DocumentStore(root=tmp_path / "documents"),
        workflow_store=WorkflowStore(root=tmp_path / "workflows"),
    )
    tools = asyncio.run(server.list_tools())
    names = {tool.name for tool in tools}
    assert {
        "get_pet_profile",
        "search_policy_documents",
        "calculate_estimated_reimbursement",
        "request_human_approval",
    }.issubset(names)

    denied = asyncio.run(server.call_tool("get_pet_profile", {"pet_id": "pet-nori"}))
    payload = json.loads(_mcp_text(denied))
    assert "error" in payload


def test_gateway_adapter_stays_disabled_by_default() -> None:
    with pytest.raises(GatewayDisabledError):
        gateway_mcp_url()


def test_approval_tool_rejects_unknown_package(tmp_path: Path) -> None:
    ctx = InvestigationContext(
        owner_id=OWNER,
        store=SampleStore(),
        invoice_id="INV-MAPLE-WELLNESS-001",
        document_store=DocumentStore(root=tmp_path / "documents"),
        workflow_store=WorkflowStore(root=tmp_path / "workflows"),
    )
    tools = {getattr(item, "tool_name", item.__name__): item for item in build_application_tools(ctx)}
    payload = json.loads(_tool_text(tools["request_human_approval"](package_id="pkg-missing", summary="x")))
    assert payload["submitted_to_insurer"] is False
    assert "error" in payload


def _tool_text(result) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        content = result.get("content") or []
        if content and isinstance(content[0], dict) and "text" in content[0]:
            return content[0]["text"]
    return str(result)


def _mcp_text(result) -> str:
    content = getattr(result, "content", None)
    if content:
        first = content[0]
        text = getattr(first, "text", None)
        if text:
            return text
    if isinstance(result, dict):
        return _tool_text(result)
    return str(result)
