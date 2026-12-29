"""Local MCP server exposing ClaimPaw tools for the current owner."""

from __future__ import annotations

import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from claimpaw.config import default_user_id
from claimpaw.repositories.document_store import DocumentStore
from claimpaw.repositories.sample_store import SampleStore
from claimpaw.repositories.workflow_store import WorkflowStore
from claimpaw.tools.application_tools import InvestigationContext, build_application_tools


def _tool_text(result: Any) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        content = result.get("content") or []
        if content and isinstance(content[0], dict) and "text" in content[0]:
            return content[0]["text"]
    return json.dumps(result, default=str)


def build_mcp_server(
    *,
    owner_id: str | None = None,
    store: SampleStore | None = None,
    document_store: DocumentStore | None = None,
    workflow_store: WorkflowStore | None = None,
) -> MCPServer:
    """Create an MCP server bound to one owner. Tool arguments cannot change the owner."""
    bound_owner = owner_id or default_user_id()
    ctx = InvestigationContext(
        owner_id=bound_owner,
        store=store or SampleStore(),
        invoice_id="",
        document_store=document_store or DocumentStore(),
        workflow_store=workflow_store or WorkflowStore(),
    )
    tools = {
        getattr(item, "tool_name", item.__name__): item for item in build_application_tools(ctx)
    }
    server = MCPServer(
        name="claimpaw",
        instructions=(
            "ClaimPaw claim-preparation tools for the current owner. "
            "These tools never submit a claim to an insurer. "
            "Reimbursement math is performed by the application, not the model."
        ),
    )

    @server.tool(name="get_pet_profile", description="Load a pet profile owned by the current user.")
    def get_pet_profile(pet_id: str) -> str:
        return _tool_text(tools["get_pet_profile"](pet_id=pet_id))

    @server.tool(
        name="get_insurance_policy",
        description="Load the insurance policy for a pet or policy id owned by the current user.",
    )
    def get_insurance_policy(policy_id: str = "", pet_id: str = "") -> str:
        return _tool_text(tools["get_insurance_policy"](policy_id=policy_id, pet_id=pet_id))

    @server.tool(
        name="extract_invoice_details",
        description="Return structured invoice fields for an invoice owned by the current user.",
    )
    def extract_invoice_details(invoice_id: str) -> str:
        return _tool_text(tools["extract_invoice_details"](invoice_id=invoice_id))

    @server.tool(
        name="search_policy_documents",
        description="Search the current user's policy text and return cited passages.",
    )
    def search_policy_documents(policy_id: str, query: str) -> str:
        return _tool_text(tools["search_policy_documents"](policy_id=policy_id, query=query))

    @server.tool(name="get_claim_history", description="Return claim history for a pet owned by the current user.")
    def get_claim_history(pet_id: str) -> str:
        return _tool_text(tools["get_claim_history"](pet_id=pet_id))

    @server.tool(
        name="calculate_estimated_reimbursement",
        description="Calculate an estimated reimbursement with deterministic Decimal math.",
    )
    def calculate_estimated_reimbursement(invoice_id: str, policy_id: str) -> str:
        return _tool_text(
            tools["calculate_estimated_reimbursement"](invoice_id=invoice_id, policy_id=policy_id)
        )

    @server.tool(
        name="identify_missing_documents",
        description="Identify missing claim documents and duplicate-claim risks.",
    )
    def identify_missing_documents(invoice_id: str, policy_id: str) -> str:
        return _tool_text(
            tools["identify_missing_documents"](invoice_id=invoice_id, policy_id=policy_id)
        )

    @server.tool(
        name="generate_claim_package",
        description="Generate a structured claim preparation package for owner review.",
    )
    def generate_claim_package(invoice_id: str, policy_id: str) -> str:
        return _tool_text(tools["generate_claim_package"](invoice_id=invoice_id, policy_id=policy_id))

    @server.tool(
        name="request_human_approval",
        description="Request owner approval. This never submits a claim to an insurer.",
    )
    def request_human_approval(package_id: str, summary: str) -> str:
        return _tool_text(tools["request_human_approval"](package_id=package_id, summary=summary))

    return server


def run_stdio_server() -> None:
    build_mcp_server().run(transport="stdio")
