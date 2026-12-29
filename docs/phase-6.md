# Phase 6 — minimum hosted launch

Phase 6 prepares ClaimPaw for a personal AWS account. The approved first launch is the minimum hosting stack. Knowledge Base and AgentCore stay off.

## Target account

| Item | Value |
| --- | --- |
| Profile | `claimpaw-personal` |
| Account | `145732032202` |
| Region | `us-east-1` |
| Do not use | default / `vivi-deploy` Ennovara credentials (`668453839565`) |

The first apply used the personal account root user after explicit launch approval. Create a least-privilege IAM Identity Center or IAM user before later Bedrock or production work.

## What was implemented

- Terraform for Cognito, S3, DynamoDB, Lambda, HTTP API, CloudFront, ECR, optional Managed Knowledge Base, and optional AgentCore Runtime/Gateway
- Account guard that refuses any account other than `145732032202`
- FastAPI `GET /ping` and `POST /invocations` for the AgentCore HTTP contract
- Mangum Lambda handler
- ARM64 AgentCore container definition
- Lambda packaging script
- CI that tests and runs `terraform validate` without deploying

Default apply flags keep Knowledge Base and AgentCore **off**. The first approved apply created hosting, auth, storage, DynamoDB, Lambda, and the empty ECR repository only.

## Live URLs

| Item | Value |
| --- | --- |
| Dashboard | `https://d27u90nlf4qxrn.cloudfront.net/` |
| HTTP API | `https://11xwv3wsml.execute-api.us-east-1.amazonaws.com` |
| Health | `{"status":"ok","phase":6,"submits_claims":false}` |
| Frontend bucket | `claimpaw-dev-frontend-145732032202` |
| Document bucket | `claimpaw-dev-documents-145732032202` |

The hosted dashboard still uses demo owner sessions. Cognito exists, but JWT validation is not wired into the dashboard.

## Architecture after an approved apply

```mermaid
flowchart LR
  Owner[Pet owner] --> CF[CloudFront]
  CF --> S3UI[S3 dashboard]
  CF --> APIGW[HTTP API]
  APIGW --> Lambda[FastAPI Lambda]
  Lambda --> Tmp["/tmp document and RAG stores"]
  Lambda --> DDB[(DynamoDB sessions and workflows)]
  Lambda --> Sample[Bundled synthetic sample-data]
  ECR[ECR ARM64 image] --> Runtime[AgentCore Runtime]
  Runtime --> Agent[ClaimPaw HTTP agent]
  Cognito[Cognito] --> Runtime
  Cognito --> Gateway[AgentCore Gateway]
```

## Cost checklist

These figures are planning estimates from public AWS pricing pages, not a quote. Confirm current prices before apply. Idle cost is not zero once resources exist.

| Resource | When it costs money | Planning note |
| --- | --- | --- |
| S3 + CloudFront | Storage, requests, data transfer | PriceClass_100; dashboard assets are small |
| Lambda + HTTP API | Invocations, duration, API requests | 1024 MB, 60 s timeout |
| DynamoDB on-demand | Reads/writes | Sessions and claim packages persist across Lambda instances |
| Cognito | Monthly active users above the free allowance | User pool itself is usually low cost at demo scale |
| CloudWatch Logs | Ingest and retention | Log retention is 14 days |
| ECR | Image storage | ARM64 image storage after a later push |
| AgentCore Runtime | Session CPU/memory | Public pricing: about `$0.1276` per ARM vCPU-hour and `$0.0169` per GB-hour, consumption billed |
| AgentCore Gateway | API calls | Public pricing: `$0.005` per 1,000 invocations |
| Managed Knowledge Base | Storage, retrieval, ingestion | Enable only after a separate approval |
| Bedrock Nova 2 Lite | Input/output tokens | Live `/invocations` stays offline unless you later add a live path |
| NAT / VPC | Not in this stack | Runtime uses public network mode |

A quiet hosting-only stack is expected to stay in the low dollars per month at demo traffic. AgentCore, Knowledge Base, Textract, and live model calls are the charges that grow with use.

## Apply is gated

Further paid resources still require an explicit approval. The packaging script uses Docker and `public.ecr.aws/lambda/python:3.13` so Linux wheels are installed. The Lambda zip installs `backend/requirements-lambda.txt` rather than the full local extra set, which keeps the artifact under Lambda's 50 MB direct-upload limit. Cross-installing from Windows without Docker fails because `mcp` depends on `pywin32`.

```powershell
$env:AWS_PROFILE="claimpaw-personal"
aws sts get-caller-identity --profile claimpaw-personal
.\.venv\Scripts\python.exe scripts\package_lambda.py
cd infrastructure\terraform
terraform plan
# terraform apply   # wait for a second approval
```

The dashboard build is uploaded to the frontend bucket. The hosted dashboard is same-origin, so `/api` does not need a browser CORS change. CloudFront custom error pages are omitted so API 403/404 responses stay JSON.

To enable AgentCore later:

1. Approve the extra spend.
2. Build and push the ARM64 image from `deploy/agent`.
3. Set `enable_agentcore = true` and `agent_container_uri`.
4. Plan again, then apply only after approval.

## Manual verification

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"
.\.venv\Scripts\python.exe -m pytest tests -q
curl.exe https://d27u90nlf4qxrn.cloudfront.net/api/health
```

Hosted dashboard check: open `https://d27u90nlf4qxrn.cloudfront.net/`, sign in as Alex Rivera, confirm Maple and Pixel, run `INV-MAPLE-WELLNESS-001`, and confirm estimate `64.00` with `submitted_to_insurer` false after owner approval. Signing in as Jordan Lee must not return Alex's package.

Local dashboard behavior is unchanged: start the API on port 8001 and Vite on 5173, then sign in as Alex Rivera.

## Remaining gaps

- Cognito hosted UI and JWT validation are not wired into the dashboard. Hosted demo sessions remain the sign-in path.
- The hosted Lambda uses bundled synthetic data. Uploaded documents and local RAG still live under `/tmp`. S3 document storage is created but not connected.
- Step Functions document workflows are not in this Terraform stack.
- Gateway targets for the local MCP tools are not created.
- AgentCore Runtime and Managed Knowledge Base were not enabled.
- AgentCore `/invocations` still requires a caller-supplied `owner_id`. Map Cognito `sub` to an owner before any public demo.
- Root credentials were used for the first apply and should be replaced before later production work.
