# Phase 1 — local proof of concept

## What was implemented

- Python package layout under `backend/claimpaw`
- Pydantic schemas for pets, policies, invoices, reimbursement, and claim packages
- Synthetic owners, pets, policies, invoices, and claim history
- Deterministic reimbursement engine using `Decimal`
- Nine mock tools with application-layer authorization
- Offline investigation runner that executes the full workflow without a model
- Optional live Strands agent and Bedrock Converse helper
- Unit tests for math, isolation, injection labeling, and workflow completion

## How it works

1. The CLI loads synthetic JSON through `SampleStore`.
2. Tools receive an `InvestigationContext` bound to one owner id.
3. The offline investigator calls the tools in the required order.
4. `calculate_estimated_reimbursement` classifies line items from documented rules, then applies deductible, coinsurance, and annual limit.
5. The claim package is marked `pending_owner_review`. Nothing is submitted.

## Manual verification

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m claimpaw list
.\.venv\Scripts\python.exe -m claimpaw calculate --invoice INV-MAPLE-WELLNESS-001
.\.venv\Scripts\python.exe -m claimpaw investigate --invoice INV-MAPLE-WELLNESS-001 --mode offline
.\.venv\Scripts\python.exe -m claimpaw investigate --invoice INV-MAPLE-MIXED-002 --mode offline
.\.venv\Scripts\python.exe -m claimpaw investigate --invoice INV-PIXEL-DENTAL-001 --mode offline
```

Live commands call Amazon Bedrock and incur charges. Run them only after you approve that spend:

```powershell
.\.venv\Scripts\python.exe -m claimpaw converse-check
.\.venv\Scripts\python.exe -m claimpaw investigate --invoice INV-MAPLE-WELLNESS-001 --mode live
```

## Remaining gaps

- PDF upload and OCR/extraction are Phase 2.
- Vector RAG is Phase 3. Phase 1 uses local keyword search over synthetic policy markdown.
- Agent workflows continue in Phase 4. The local FastAPI and React dashboard arrive in Phase 5. Cognito and AgentCore hosting are later phases.
- Live agent behavior has not been measured yet.
