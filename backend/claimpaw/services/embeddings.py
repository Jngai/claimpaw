"""Local hashing embeddings and optional Titan Text Embeddings V2."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re

import boto3
from botocore.config import Config

from claimpaw.config import aws_region

TOKEN = re.compile(r"[a-z0-9]+")
LOCAL_DIM = 256
TITAN_MODEL_ID = "amazon.titan-embed-text-v2:0"


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


def _l2_normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def embed_local(text: str, dim: int = LOCAL_DIM) -> list[float]:
    vector = [0.0] * dim
    tokens = tokenize(text)
    if not tokens:
        return vector
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign
    return _l2_normalize(vector)


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True))


def bedrock_embeddings_enabled() -> bool:
    return os.getenv("CLAIMPAW_ENABLE_BEDROCK_EMBEDDINGS", "").lower() in {"1", "true", "yes"}


def embed_titan(text: str) -> list[float]:
    if not bedrock_embeddings_enabled():
        raise RuntimeError(
            "Bedrock embeddings are disabled. Set CLAIMPAW_ENABLE_BEDROCK_EMBEDDINGS=true "
            "only after approving Titan embedding charges."
        )
    client = boto3.client(
        "bedrock-runtime",
        region_name=aws_region(),
        config=Config(retries={"max_attempts": 5, "mode": "adaptive"}),
    )
    response = client.invoke_model(
        modelId=TITAN_MODEL_ID,
        accept="application/json",
        contentType="application/json",
        body=json.dumps({"inputText": text, "dimensions": 256, "normalize": True}),
    )
    payload = json.loads(response["body"].read())
    return payload["embedding"]


def embed_text(text: str) -> list[float]:
    if bedrock_embeddings_enabled():
        return embed_titan(text)
    return embed_local(text)
