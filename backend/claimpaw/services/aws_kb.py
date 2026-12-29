"""Optional Bedrock Knowledge Base retrieval. Disabled unless explicitly enabled."""

from __future__ import annotations

import os

import boto3
from botocore.config import Config

from claimpaw.config import aws_region


class KnowledgeBaseDisabledError(RuntimeError):
    """Raised when a paid Knowledge Base query is requested without opt-in."""


def knowledge_base_enabled() -> bool:
    return os.getenv("CLAIMPAW_ENABLE_BEDROCK_KB", "").lower() in {"1", "true", "yes"}


def retrieve_from_knowledge_base(query: str, knowledge_base_id: str | None = None) -> dict:
    if not knowledge_base_enabled():
        raise KnowledgeBaseDisabledError(
            "Bedrock Knowledge Base retrieval is disabled. Set CLAIMPAW_ENABLE_BEDROCK_KB=true "
            "only after a knowledge base has been approved and created."
        )
    kb_id = knowledge_base_id or os.getenv("CLAIMPAW_KNOWLEDGE_BASE_ID")
    if not kb_id:
        raise KnowledgeBaseDisabledError("CLAIMPAW_KNOWLEDGE_BASE_ID is required for KB retrieval.")
    client = boto3.client(
        "bedrock-agent-runtime",
        region_name=aws_region(),
        config=Config(retries={"max_attempts": 5, "mode": "adaptive"}),
    )
    response = client.retrieve(
        knowledgeBaseId=kb_id,
        retrievalQuery={"text": query},
    )
    return {
        "knowledge_base_id": kb_id,
        "result_count": len(response.get("retrievalResults", [])),
        "results": response.get("retrievalResults", []),
    }
