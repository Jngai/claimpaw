# Phase 4 — agent workflows

## What was implemented

- Real application tools backed by sample data, uploaded documents, RAG, and deterministic reimbursement
- Missing-document checks that consider uploaded medical records and EOBs
- Persisted claim packages and approval records under `.data/workflows`
- Owner approve/reject commands that never submit a claim to an insurer
- Local MCP server using MCP SDK 2.x `MCPServer` over stdio
- Gated AgentCore Gateway adapter. No gateway was created.

The original ClaimPaw spec maps Phase 4 to agent workflows. FastAPI and React remain Phase 5.

## How it works

1. Investigation tools are bound to one owner id. MCP tool arguments cannot supply a different owner.
2. `generate_claim_package` writes the package for later review.
3. `request_human_approval` records `pending_owner_review` with `submitted_to_insurer: false`.
4. `packages approve` records owner approval for the owner's records only.
5. `python -m claimpaw mcp-server` exposes the same tools over MCP stdio.
6. AgentCore Gateway can later front that MCP server as a remote target through `bedrock-agentcore-control` `create_gateway_target`. That step requires explicit approval.

## Manual verification

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m claimpaw investigate --invoice INV-MAPLE-WELLNESS-001 --mode offline
.\.venv\Scripts\python.exe -m claimpaw packages list
.\.venv\Scripts\python.exe -m claimpaw mcp-tools
.\.venv\Scripts\python.exe -m claimpaw gateway-status
```

Copy a `package_id` from the investigation output, then:

```powershell
.\.venv\Scripts\python.exe -m claimpaw packages show --package-id pkg-xxxxxxxxxxxx
.\.venv\Scripts\python.exe -m claimpaw packages approve --package-id pkg-xxxxxxxxxxxx --note "Owner reviewed"
```

The approval record must keep `submitted_to_insurer` false.

To confirm uploaded evidence is used:

```powershell
.\.venv\Scripts\python.exe -m claimpaw documents upload --file sample-data\pdfs\MR-MAPLE-WELLNESS-001.pdf --type medical_record --pet-id pet-maple
.\.venv\Scripts\python.exe -m claimpaw investigate --invoice INV-MAPLE-WELLNESS-001 --mode offline
```

## Remaining gaps

- AgentCore Gateway has not been created or invoked.
- The local MCP server currently uses stdio. Streamable HTTP is available in MCP SDK 2.x and can be enabled later for a Gateway target.
- FastAPI endpoints and the React dashboard are Phase 5. Cognito remains a later AWS step.
- Live Strands tool-calling through MCP has not been measured.
