"""Amazon Bedrock Converse helpers. Live calls incur inference charges."""

from __future__ import annotations

import boto3
from botocore.config import Config

from claimpaw.config import aws_region, max_tokens, model_id


def bedrock_runtime_client():
    return boto3.client(
        "bedrock-runtime",
        region_name=aws_region(),
        config=Config(retries={"max_attempts": 5, "mode": "adaptive"}),
    )


def converse_text(prompt: str, system: str | None = None) -> dict:
    client = bedrock_runtime_client()
    request: dict = {
        "modelId": model_id(),
        "messages": [{"role": "user", "content": [{"text": prompt}]}],
        "inferenceConfig": {"maxTokens": max_tokens(), "temperature": 0.2},
    }
    if system:
        request["system"] = [{"text": system}]
    response = client.converse(**request)
    text_blocks = [
        block.get("text", "")
        for block in response.get("output", {}).get("message", {}).get("content", [])
        if "text" in block
    ]
    usage = response.get("usage", {})
    return {
        "model_id": model_id(),
        "text": "".join(text_blocks).strip(),
        "stop_reason": response.get("stopReason"),
        "usage": {
            "input_tokens": usage.get("inputTokens"),
            "output_tokens": usage.get("outputTokens"),
            "total_tokens": usage.get("totalTokens"),
        },
        "latency_ms": response.get("metrics", {}).get("latencyMs"),
    }
