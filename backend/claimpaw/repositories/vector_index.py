"""Local JSON vector index with metadata stored beside each chunk."""

from __future__ import annotations

import json
from pathlib import Path

from claimpaw.config import rag_index_dir
from claimpaw.schemas.rag import PolicyChunk


def rag_index_path() -> Path:
    return rag_index_dir() / "policy_index.json"


class VectorIndex:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or rag_index_path()
        self.chunks: list[PolicyChunk] = []
        if self.path.exists():
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            self.chunks = [PolicyChunk.model_validate(item) for item in payload]

    def replace_all(self, chunks: list[PolicyChunk]) -> None:
        self.chunks = chunks
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps([chunk.model_dump(mode="json") for chunk in chunks], indent=2),
            encoding="utf-8",
        )

    def filter(
        self,
        *,
        owner_id: str,
        pet_id: str | None = None,
        policy_id: str | None = None,
    ) -> list[PolicyChunk]:
        results = [chunk for chunk in self.chunks if chunk.owner_id == owner_id]
        if pet_id:
            results = [chunk for chunk in results if chunk.pet_id == pet_id]
        if policy_id:
            results = [chunk for chunk in results if chunk.policy_id == policy_id]
        return results
