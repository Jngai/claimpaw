# ClaimPaw architecture

ClaimPaw is a claims-preparation system for pet owners. It extracts document facts, retrieves policy language, estimates reimbursement with deterministic code, and keeps the owner in the approval loop. It does not submit claims or guarantee coverage.

## Target architecture

```mermaid
flowchart LR
  Owner[Pet owner] --> UI[React dashboard]
  UI --> Cognito[Amazon Cognito]
  UI --> API[FastAPI application]
  API --> DDB[(Amazon DynamoDB)]
  API --> S3[(Amazon S3 documents)]
  API --> SFN[AWS Step Functions]
  SFN --> Extract[Bedrock Data Automation or Textract]
  SFN --> KB[Bedrock Knowledge Base]
  API --> Runtime[AgentCore Runtime]
  Runtime --> Agent[Strands claims agent]
  Agent --> Gateway[AgentCore Gateway MCP tools]
  Gateway --> API
  Agent --> Guardrails[Bedrock Guardrails]
  Agent --> KB
  Agent --> Converse[Bedrock Converse API]
  API --> Obs[CloudWatch and OpenTelemetry]
  Runtime --> Obs
```

## Trust boundaries

1. The browser is untrusted. Cognito authenticates the owner; the API authorizes every record access.
2. Uploaded documents and retrieved passages are untrusted data. They are never treated as instructions.
3. Model-selected tool arguments are untrusted. Tools re-check ownership using the authenticated user id, not a model-supplied owner id.
4. Reimbursement math lives in Python `Decimal` functions with unit tests. The model may request a calculation; it may not author the result.

## Agent workflow

```mermaid
flowchart TD
  Start[Start investigation] --> Invoice[extract_invoice_details]
  Invoice --> Pet[get_pet_profile]
  Pet --> Policy[get_insurance_policy]
  Policy --> History[get_claim_history]
  History --> Search[search_policy_documents]
  Search --> Calc[calculate_estimated_reimbursement]
  Calc --> Missing[identify_missing_documents]
  Missing --> Package[generate_claim_package]
  Package --> Approve[request_human_approval]
  Approve --> Review[Owner reviews package]
  Review --> Stop[No insurer submission]
```

## Phase mapping

| Phase | Runtime | AWS spend |
| --- | --- | --- |
| 1 Local PoC | Local Python, synthetic JSON, optional Bedrock Converse | None unless `--mode live` or `converse-check` is used |
| 2 Document intelligence | Local PDF store and extraction; Textract/BDA adapters gated | None unless AWS extraction is enabled |
| 3 RAG | Local cited retrieval now; Managed Knowledge Base after approval | None unless Titan embeddings or a Knowledge Base are enabled |
| 4 Agent workflows | Local application tools, MCP server, persisted owner approval; Gateway gated | None unless AgentCore Gateway is created |
| 5 Full stack | Local FastAPI + React dashboard with demo sessions | None unless the app is later hosted |
| 6 Deployment | Terraform hosting stack live on CloudFront/Lambda/DynamoDB; AgentCore/KB still gated | Minimum hosting applied in personal account `145732032202` |
| 7 Evaluation | Offline eval harness plus optional live runs | Eval inference |

## Key decisions

- Use Bedrock Converse, not InvokeModel, for a single request shape across Nova and Claude.
- Use Strands Agents on AgentCore Runtime rather than classic Bedrock Agents, which are in maintenance mode and closed to new customers.
- Default the local agent model to `us.amazon.nova-2-lite-v1:0`. In `us-east-1` this model requires the US inference profile.
- Phase 3 uses a local owner-filtered index so RAG can run without paid AWS resources. Prefer a Managed Knowledge Base later unless metadata isolation requirements force a customer-managed store.
- Keep Step Functions for asynchronous document workflows. Keep reimbursement synchronous and deterministic.
