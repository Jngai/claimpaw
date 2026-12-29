"""Command-line interface for the local ClaimPaw proof of concept."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from claimpaw.agents.investigator import run_live_investigation, run_offline_investigation
from claimpaw.config import default_user_id, model_id
from claimpaw.mcp_server import build_mcp_server, run_stdio_server
from claimpaw.repositories.document_store import DocumentStore
from claimpaw.repositories.sample_store import SampleStore
from claimpaw.repositories.workflow_store import WorkflowStore
from claimpaw.schemas.document import DocumentType
from claimpaw.services.agentcore_gateway import describe_gateway_integration
from claimpaw.services.aws_documents import analyze_expense_local_pdf
from claimpaw.services.bedrock import converse_text
from claimpaw.services.documents import extract_stored_document, upload_pdf
from claimpaw.services.rag import answer_policy_question, ingest_policies, retrieve
from claimpaw.services.rag_eval import evaluate_retrieval
from claimpaw.services.reimbursement import calculate_estimated_reimbursement
from claimpaw.services.sample_pdfs import generate_sample_pdfs


def _print(payload) -> None:
    if hasattr(payload, "model_dump"):
        payload = payload.model_dump(mode="json")
    print(json.dumps(payload, default=str, indent=2))


def cmd_list(args: argparse.Namespace) -> int:
    store = SampleStore()
    owner_id = args.user_id
    _print(
        {
            "owner_id": owner_id,
            "pets": [pet.model_dump(mode="json") for pet in store.list_pets(owner_id)],
            "invoices": [
                {
                    "invoice_id": invoice.invoice_id,
                    "pet_name": invoice.pet_name,
                    "date_of_service": invoice.date_of_service.isoformat(),
                    "invoice_total": str(invoice.invoice_total),
                }
                for invoice in store.list_invoices(owner_id)
            ],
        }
    )
    return 0


def cmd_calculate(args: argparse.Namespace) -> int:
    store = SampleStore()
    invoice = store.get_invoice(args.invoice, args.user_id)
    policy = store.get_policy_for_pet(invoice.pet_id, args.user_id)
    _print(calculate_estimated_reimbursement(invoice, policy))
    return 0


def cmd_investigate(args: argparse.Namespace) -> int:
    if args.mode == "live":
        print(
            "Live mode calls Amazon Bedrock and incurs on-demand inference charges.",
            file=sys.stderr,
        )
        result = run_live_investigation(args.invoice, args.user_id)
    else:
        result = run_offline_investigation(args.invoice, args.user_id)
    _print(result)
    return 0


def cmd_generate_pdfs(args: argparse.Namespace) -> int:
    paths = generate_sample_pdfs()
    _print({"generated": [str(path) for path in paths]})
    return 0


def cmd_upload(args: argparse.Namespace) -> int:
    record = upload_pdf(
        owner_id=args.user_id,
        source_path=Path(args.file),
        document_type=DocumentType(args.type),
        pet_id=args.pet_id,
    )
    _print(record)
    return 0


def cmd_extract(args: argparse.Namespace) -> int:
    _print(extract_stored_document(args.document_id, args.user_id))
    return 0


def cmd_list_documents(args: argparse.Namespace) -> int:
    store = DocumentStore()
    _print([item.model_dump(mode="json") for item in store.list_documents(args.user_id)])
    return 0


def cmd_textract_expense(args: argparse.Namespace) -> int:
    print(
        "This command calls Amazon Textract AnalyzeExpense and incurs AWS charges.",
        file=sys.stderr,
    )
    store = DocumentStore()
    path = store.pdf_path(args.document_id, args.user_id)
    result = analyze_expense_local_pdf(path)
    _print(
        {
            "extractor": result["extractor"],
            "page_count": result["page_count"],
            "expense_document_count": result["expense_document_count"],
        }
    )
    return 0


def cmd_rag_ingest(args: argparse.Namespace) -> int:
    count = ingest_policies()
    _print({"indexed_chunks": count})
    return 0


def cmd_rag_search(args: argparse.Namespace) -> int:
    hits = retrieve(args.query, owner_id=args.user_id, policy_id=args.policy_id)
    _print([hit.model_dump(mode="json") for hit in hits])
    return 0


def cmd_rag_ask(args: argparse.Namespace) -> int:
    _print(answer_policy_question(args.question, owner_id=args.user_id, policy_id=args.policy_id))
    return 0


def cmd_rag_eval(args: argparse.Namespace) -> int:
    _print(evaluate_retrieval())
    return 0


def cmd_mcp_server(args: argparse.Namespace) -> int:
    run_stdio_server()
    return 0


def cmd_mcp_tools(args: argparse.Namespace) -> int:
    import asyncio

    server = build_mcp_server(owner_id=args.user_id)
    tools = asyncio.run(server.list_tools())
    _print([{"name": tool.name, "description": tool.description} for tool in tools])
    return 0


def cmd_gateway_status(args: argparse.Namespace) -> int:
    _print(describe_gateway_integration())
    return 0


def cmd_packages_list(args: argparse.Namespace) -> int:
    _print(WorkflowStore().list_packages(args.user_id))
    return 0


def cmd_packages_show(args: argparse.Namespace) -> int:
    store = WorkflowStore()
    _print(
        {
            "package": store.get_package(args.package_id, args.user_id),
            "approval": store.get_approval(args.package_id, args.user_id),
        }
    )
    return 0


def cmd_packages_approve(args: argparse.Namespace) -> int:
    _print(WorkflowStore().decide(args.package_id, args.user_id, approved=True, note=args.note))
    return 0


def cmd_packages_reject(args: argparse.Namespace) -> int:
    _print(WorkflowStore().decide(args.package_id, args.user_id, approved=False, note=args.note))
    return 0


def cmd_converse_check(args: argparse.Namespace) -> int:
    print(
        f"Calling Bedrock Converse with model {model_id()}. This incurs inference charges.",
        file=sys.stderr,
    )
    _print(
        converse_text(
            "Reply with the single sentence: ClaimPaw Bedrock Converse check succeeded.",
            system="You are a terse system check.",
        )
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ClaimPaw local CLI")
    parser.add_argument("--user-id", default=default_user_id())
    sub = parser.add_subparsers(dest="command", required=True)

    list_parser = sub.add_parser("list", help="List synthetic pets and invoices for the current user")
    list_parser.set_defaults(func=cmd_list)

    calc_parser = sub.add_parser("calculate", help="Run deterministic reimbursement for an invoice")
    calc_parser.add_argument("--invoice", required=True)
    calc_parser.set_defaults(func=cmd_calculate)

    investigate_parser = sub.add_parser("investigate", help="Run a claim investigation")
    investigate_parser.add_argument("--invoice", required=True)
    investigate_parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    investigate_parser.set_defaults(func=cmd_investigate)

    converse_parser = sub.add_parser("converse-check", help="Send a minimal Bedrock Converse request")
    converse_parser.set_defaults(func=cmd_converse_check)

    docs = sub.add_parser("documents", help="Upload and extract local PDF documents")
    docs_sub = docs.add_subparsers(dest="documents_command", required=True)

    gen_parser = docs_sub.add_parser("generate-samples", help="Write synthetic sample PDFs")
    gen_parser.set_defaults(func=cmd_generate_pdfs)

    upload_parser = docs_sub.add_parser("upload", help="Store a PDF for the current user")
    upload_parser.add_argument("--file", required=True)
    upload_parser.add_argument("--type", required=True, choices=[item.value for item in DocumentType])
    upload_parser.add_argument("--pet-id")
    upload_parser.set_defaults(func=cmd_upload)

    extract_parser = docs_sub.add_parser("extract", help="Extract structured fields from a stored PDF")
    extract_parser.add_argument("--document-id", required=True)
    extract_parser.set_defaults(func=cmd_extract)

    list_docs = docs_sub.add_parser("list", help="List stored documents for the current user")
    list_docs.set_defaults(func=cmd_list_documents)

    textract_parser = docs_sub.add_parser(
        "textract-expense",
        help="Optional paid Textract AnalyzeExpense call for a stored invoice PDF",
    )
    textract_parser.add_argument("--document-id", required=True)
    textract_parser.set_defaults(func=cmd_textract_expense)

    rag = sub.add_parser("rag", help="Ingest, search, ask, and evaluate policy retrieval")
    rag_sub = rag.add_subparsers(dest="rag_command", required=True)

    ingest_parser = rag_sub.add_parser("ingest", help="Chunk and index synthetic policy documents")
    ingest_parser.set_defaults(func=cmd_rag_ingest)

    search_parser = rag_sub.add_parser("search", help="Retrieve cited policy passages")
    search_parser.add_argument("--policy-id", required=True)
    search_parser.add_argument("--query", required=True)
    search_parser.set_defaults(func=cmd_rag_search)

    ask_parser = rag_sub.add_parser("ask", help="Answer a policy question with citations")
    ask_parser.add_argument("--policy-id", required=True)
    ask_parser.add_argument("--question", required=True)
    ask_parser.set_defaults(func=cmd_rag_ask)

    eval_parser = rag_sub.add_parser("eval", help="Run retrieval evaluation scenarios")
    eval_parser.set_defaults(func=cmd_rag_eval)

    mcp_parser = sub.add_parser("mcp-server", help="Run the local ClaimPaw MCP server over stdio")
    mcp_parser.set_defaults(func=cmd_mcp_server)

    mcp_tools_parser = sub.add_parser("mcp-tools", help="List tools exposed by the local MCP server")
    mcp_tools_parser.set_defaults(func=cmd_mcp_tools)

    gateway_parser = sub.add_parser(
        "gateway-status",
        help="Show the gated AgentCore Gateway mapping without creating AWS resources",
    )
    gateway_parser.set_defaults(func=cmd_gateway_status)

    packages = sub.add_parser("packages", help="Review persisted claim packages and owner decisions")
    packages_sub = packages.add_subparsers(dest="packages_command", required=True)

    packages_list = packages_sub.add_parser("list", help="List persisted packages for the current user")
    packages_list.set_defaults(func=cmd_packages_list)

    packages_show = packages_sub.add_parser("show", help="Show a package and its approval record")
    packages_show.add_argument("--package-id", required=True)
    packages_show.set_defaults(func=cmd_packages_show)

    packages_approve = packages_sub.add_parser(
        "approve",
        help="Record owner approval. This never submits a claim to an insurer.",
    )
    packages_approve.add_argument("--package-id", required=True)
    packages_approve.add_argument("--note")
    packages_approve.set_defaults(func=cmd_packages_approve)

    packages_reject = packages_sub.add_parser("reject", help="Record owner rejection of a package")
    packages_reject.add_argument("--package-id", required=True)
    packages_reject.add_argument("--note")
    packages_reject.set_defaults(func=cmd_packages_reject)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:  # CLI boundary: present a clean error without leaking internals.
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
