# ClaimPaw

AI-assisted pet insurance claims preparation. ClaimPaw helps a pet owner organize records, inspect policy language, estimate reimbursement, and review a claim package. It does not submit claims, diagnose conditions, or guarantee insurer approval.

This repository is a portfolio project. Demonstration data is synthetic.

## Current status

Phase 1 through Phase 5 run locally. Phase 6 hosting is live in personal AWS account `145732032202` as a minimum stack: CloudFront, S3 dashboard, HTTP API, Lambda FastAPI, DynamoDB sessions and claim packages, and synthetic sample data. Knowledge Base and AgentCore remain off.

Hosted dashboard: [https://d27u90nlf4qxrn.cloudfront.net/](https://d27u90nlf4qxrn.cloudfront.net/)

Local capabilities:

- Deterministic reimbursement calculations
- Synthetic pets, policies, invoices, and claim history
- Investigation tools with owner-level isolation
- Offline CLI investigation
- PDF upload, structured extraction, and page provenance
- Policy RAG with citations, metadata isolation, and retrieval evaluation
- Application tools, local MCP server, persisted claim packages, and owner approval
- FastAPI API and React dashboard with local demo sessions
- Optional Amazon Bedrock Converse, Strands agent, Textract, Knowledge Base, and AgentCore Gateway paths

Architecture and phase notes are in [docs/architecture.md](docs/architecture.md), [docs/phase-1.md](docs/phase-1.md), [docs/phase-2.md](docs/phase-2.md), [docs/phase-3.md](docs/phase-3.md), [docs/phase-4.md](docs/phase-4.md), [docs/phase-5.md](docs/phase-5.md), and [docs/phase-6.md](docs/phase-6.md).

## Local setup

Python 3.11+ is required. This machine was verified with Python 3.13.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"
.\.venv\Scripts\python.exe -m pytest tests -q
```

Copy `.env.example` to `.env` if you want to override the default demo user or model id.

## Phase 1 demo

```powershell
.\.venv\Scripts\python.exe -m claimpaw list
.\.venv\Scripts\python.exe -m claimpaw investigate --invoice INV-MAPLE-WELLNESS-001 --mode offline
.\.venv\Scripts\python.exe -m claimpaw documents generate-samples
```

Upload and extract a synthetic invoice PDF:

```powershell
.\.venv\Scripts\python.exe -m claimpaw documents upload --file sample-data\pdfs\INV-MAPLE-WELLNESS-001.pdf --type veterinary_invoice --pet-id pet-maple
```

Useful invoices:

| Invoice | Scenario |
| --- | --- |
| `INV-MAPLE-WELLNESS-001` | Eligible wellness visit after a partially used deductible |
| `INV-MAPLE-MIXED-002` | Partially eligible invoice with cosmetic grooming excluded |
| `INV-PIXEL-DENTAL-001` | Dental exclusion |
| `INV-PIXEL-WAIT-002` | Illness waiting period |
| `INV-PIXEL-DUP-003` | Duplicate claim |
| `INV-MAPLE-INJECT-004` | Malicious instructions embedded in invoice text |

## Phase 3 demo

```powershell
.\.venv\Scripts\python.exe -m claimpaw rag ingest
.\.venv\Scripts\python.exe -m claimpaw rag ask --policy-id POL-MAPLE-GOLD --question "Does my policy mention coverage for dental procedures?"
.\.venv\Scripts\python.exe -m claimpaw rag ask --policy-id POL-PIXEL-BASIC --question "What exclusions apply to dental cleaning?"
.\.venv\Scripts\python.exe -m claimpaw rag eval
```

Searching another owner's policy must fail:

```powershell
.\.venv\Scripts\python.exe -m claimpaw rag search --policy-id POL-NORI-PLUS --query "deductible"
```

## Phase 4 demo

```powershell
.\.venv\Scripts\python.exe -m claimpaw investigate --invoice INV-MAPLE-WELLNESS-001 --mode offline
.\.venv\Scripts\python.exe -m claimpaw packages list
.\.venv\Scripts\python.exe -m claimpaw mcp-tools
.\.venv\Scripts\python.exe -m claimpaw gateway-status
```

Copy the generated `package_id`, then record an owner decision. Approval still does not submit a claim:

```powershell
.\.venv\Scripts\python.exe -m claimpaw packages approve --package-id pkg-xxxxxxxxxxxx --note "Owner reviewed"
```

## Phase 5 demo

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn claimpaw.api.app:app --host 127.0.0.1 --port 8001
```

Start the dashboard:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173` and sign in as Alex Rivera.

## Phase 6 status

The minimum hosting stack is applied in personal account `145732032202`. Sign in on the hosted dashboard with a demo owner such as Alex Rivera. ClaimPaw still does not submit claims.

Knowledge Base, AgentCore Runtime/Gateway, Cognito JWT dashboard auth, S3 document storage, and Step Functions remain off until a later approval. Details are in [docs/phase-6.md](docs/phase-6.md).

## Safety notes

- Do not use root AWS credentials for application development. Create a least-privilege IAM role or user before any live Bedrock calls.
- Live model commands are opt-in because they incur inference charges.
- Uploaded or sample document text is treated as untrusted data.

## Disclaimer

ClaimPaw estimates are preparation aids based on documented sample policy terms. They are not coverage determinations.
