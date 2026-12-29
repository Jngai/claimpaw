# Phase 3 — policy RAG

## What was implemented

- Policy ingestion from synthetic markdown policies
- Section-aware chunking with owner, pet, and policy metadata
- Local hashing embeddings and cosine/lexical hybrid retrieval
- Metadata filters applied in the application layer before ranking
- Cited answers that separate policy quotations from interpretation
- Retrieval evaluation scenarios, including unauthorized access
- Optional Titan embeddings and Bedrock Knowledge Base `Retrieve` adapters, disabled by default

## How it works

1. `rag ingest` chunks each policy and writes `.data/rag/policy_index.json`.
2. `rag search` authorizes the policy, filters chunks to the current owner/pet/policy, then ranks.
3. `rag ask` returns quoted evidence plus a conservative interpretation and a coverage disclaimer.
4. `search_policy_documents` now uses this retriever instead of keyword paragraph scan.
5. Managed Knowledge Base retrieval uses `bedrock-agent-runtime` `Retrieve` only after `CLAIMPAW_ENABLE_BEDROCK_KB=true` and a knowledge base ID are provided.

Local embeddings are a deterministic stand-in so Phase 3 can run without AWS. They are not Titan embeddings.

## Measured retrieval results

`python -m claimpaw rag eval` was run against the 8 synthetic scenarios in `evaluations/retrieval_scenarios.json`:

| Metric | Measured value |
| --- | --- |
| Scenarios | 8 |
| Passed | 8 |
| Hit rate | 1.0 |
| Citation accuracy | 1.0 |
| Isolation accuracy | 1.0 |

These numbers describe this small synthetic corpus with local hashing embeddings. They are not a claim about production Knowledge Base performance.

## Manual verification

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m claimpaw rag ingest
.\.venv\Scripts\python.exe -m claimpaw rag ask --policy-id POL-MAPLE-GOLD --question "Does my policy mention coverage for dental procedures?"
.\.venv\Scripts\python.exe -m claimpaw rag ask --policy-id POL-PIXEL-BASIC --question "What exclusions apply to dental cleaning?"
.\.venv\Scripts\python.exe -m claimpaw rag eval
.\.venv\Scripts\python.exe -m claimpaw rag search --policy-id POL-NORI-PLUS --query "deductible"
```

The last command should fail with access denied for the default demo owner.

## Remaining gaps

- No Bedrock Knowledge Base has been created.
- Local hashing embeddings are weaker than Titan Text Embeddings V2.
- Generated answers are template-based unless a later live model path is approved.
- User-level Knowledge Base metadata filters still need to be enforced in AWS after a KB exists.
