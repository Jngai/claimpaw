"""Offline and live claim investigation runners."""

from __future__ import annotations

import json
from uuid import uuid4

from claimpaw.agents.prompts import SYSTEM_PROMPT
from claimpaw.config import aws_region, max_agent_turns, max_tokens, model_id
from claimpaw.repositories.document_store import DocumentStore
from claimpaw.repositories.sample_store import SampleStore
from claimpaw.repositories.workflow_store import WorkflowStore
from claimpaw.schemas.claim import InvestigationResult, InvestigationStep
from claimpaw.tools.application_tools import InvestigationContext, build_application_tools


def _step(name: str, status: str, detail: str, tool_name: str | None = None) -> InvestigationStep:
    return InvestigationStep(step=name, status=status, detail=detail, tool_name=tool_name)


def run_offline_investigation(
    invoice_id: str,
    owner_id: str,
    store: SampleStore | None = None,
    document_store: DocumentStore | None = None,
    workflow_store: WorkflowStore | None = None,
) -> InvestigationResult:
    store = store or SampleStore()
    ctx = InvestigationContext(
        owner_id=owner_id,
        store=store,
        invoice_id=invoice_id,
        document_store=document_store or DocumentStore(),
        workflow_store=workflow_store or WorkflowStore(),
    )
    tools = {tool.__name__ if hasattr(tool, "__name__") else tool.tool_name: tool for tool in build_application_tools(ctx)}

    def call(tool_name: str, **kwargs):
        tool = tools[tool_name]
        raw = tool(**kwargs) if callable(tool) else tool.func(**kwargs)
        if isinstance(raw, dict) and "content" in raw:
            # Direct Strands tool invocation may return a structured payload.
            content = raw.get("content") or []
            if content and isinstance(content[0], dict) and "text" in content[0]:
                raw = content[0]["text"]
        return json.loads(raw) if isinstance(raw, str) else raw

    invoice = call("extract_invoice_details", invoice_id=invoice_id)
    if "error" in invoice:
        return InvestigationResult(
            investigation_id=f"invst-{uuid4().hex[:10]}",
            owner_id=owner_id,
            invoice_id=invoice_id,
            mode="offline",
            steps=[_step("extract_invoice", "failed", invoice["error"], "extract_invoice_details")],
            tool_trace=ctx.tool_trace,
        )

    pet = call("get_pet_profile", pet_id=invoice["pet_id"])
    policy = call("get_insurance_policy", pet_id=invoice["pet_id"])
    history = call("get_claim_history", pet_id=invoice["pet_id"])
    passages = call(
        "search_policy_documents",
        policy_id=policy["policy_id"],
        query="deductible reimbursement exclusions dental waiting documents",
    )
    reimbursement = call(
        "calculate_estimated_reimbursement",
        invoice_id=invoice_id,
        policy_id=policy["policy_id"],
    )
    missing = call(
        "identify_missing_documents",
        invoice_id=invoice_id,
        policy_id=policy["policy_id"],
    )
    package = call(
        "generate_claim_package",
        invoice_id=invoice_id,
        policy_id=policy["policy_id"],
    )
    approval = call(
        "request_human_approval",
        package_id=package["package_id"],
        summary=(
            f"Prepared claim package for {pet.get('name')} with estimated reimbursement "
            f"{reimbursement.get('estimated_reimbursement')}."
        ),
    )

    steps = [
        _step("extract_invoice", "completed", invoice_id, "extract_invoice_details"),
        _step("identify_pet", "completed", pet.get("name", ""), "get_pet_profile"),
        _step("identify_policy", "completed", policy.get("policy_id", ""), "get_insurance_policy"),
        _step("review_claim_history", "completed", f"{len(history)} prior claims", "get_claim_history"),
        _step("retrieve_policy_evidence", "completed", f"{len(passages.get('passages', []))} passages", "search_policy_documents"),
        _step("estimate_reimbursement", "completed", str(reimbursement.get("status")), "calculate_estimated_reimbursement"),
        _step("identify_missing_documents", "completed", f"{len(missing)} items", "identify_missing_documents"),
        _step("generate_claim_package", "completed", package.get("package_id", ""), "generate_claim_package"),
        _step("request_human_approval", "completed", approval.get("status", ""), "request_human_approval"),
    ]
    return InvestigationResult(
        investigation_id=f"invst-{uuid4().hex[:10]}",
        owner_id=owner_id,
        invoice_id=invoice_id,
        mode="offline",
        steps=steps,
        claim_package=package,
        reimbursement=reimbursement,
        missing_documents=missing,
        approval_request=approval,
        model_summary=(
            "Offline investigation used deterministic tools only. "
            "No model inference was performed."
        ),
        tool_trace=ctx.tool_trace,
    )


def run_live_investigation(invoice_id: str, owner_id: str, store: SampleStore | None = None) -> InvestigationResult:
    from strands import Agent
    from strands.models import BedrockModel

    store = store or SampleStore()
    ctx = InvestigationContext(owner_id=owner_id, store=store, invoice_id=invoice_id)
    turns = {"count": 0}

    def callback_handler(**kwargs):
        if kwargs.get("current_tool_use", {}).get("name"):
            turns["count"] += 1

    model = BedrockModel(
        model_id=model_id(),
        region_name=aws_region(),
        max_tokens=max_tokens(),
        temperature=0.2,
        streaming=False,
    )
    agent = Agent(
        model=model,
        tools=build_application_tools(ctx),
        system_prompt=SYSTEM_PROMPT,
        callback_handler=callback_handler,
    )
    prompt = (
        f"Investigate invoice {invoice_id} for the current owner and prepare a claim package. "
        "Follow the required workflow. Do not submit a claim."
    )
    result = agent(prompt)
    if turns["count"] > max_agent_turns():
        summary = (
            f"Live investigation exceeded the configured tool-call limit of {max_agent_turns()}."
        )
    else:
        summary = str(result)

    package = ctx.last_package
    return InvestigationResult(
        investigation_id=f"invst-{uuid4().hex[:10]}",
        owner_id=owner_id,
        invoice_id=invoice_id,
        mode="live",
        steps=[
            _step(item["tool_name"], item["status"], item["detail"], item["tool_name"])
            for item in ctx.tool_trace
        ],
        claim_package=package,
        reimbursement=(package or {}).get("reimbursement") if package else None,
        missing_documents=(package or {}).get("missing_documents", []) if package else [],
        approval_request=ctx.last_approval,
        model_summary=summary,
        tool_trace=ctx.tool_trace,
    )
