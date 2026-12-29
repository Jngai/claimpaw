# ADR 001: Local-first Phase 1 with optional Bedrock

## Status

Accepted

## Context

ClaimPaw needs a defensible foundation before any paid AWS resources are created. Reimbursement math, authorization, and claim-package structure can be proven locally. Model quality cannot.

## Decision

Phase 1 stores synthetic records as JSON, runs tools in-process, and defaults the CLI to an offline investigation. Bedrock Converse and the Strands agent are implemented but gated behind explicit live commands.

## Consequences

- Unit tests run without AWS credentials or charges.
- Live tool-calling quality remains unverified until a Bedrock run is approved.
- Later phases can replace `SampleStore` with DynamoDB and S3 without changing reimbursement rules.
