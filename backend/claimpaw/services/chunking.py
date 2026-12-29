"""Policy document chunking that preserves section provenance."""

from __future__ import annotations

from claimpaw.schemas.policy import InsurancePolicy
from claimpaw.schemas.rag import PolicyChunk


def chunk_policy_markdown(policy: InsurancePolicy, markdown: str) -> list[PolicyChunk]:
    chunks: list[PolicyChunk] = []
    current_section = "preamble"
    buffer: list[str] = []

    def flush() -> None:
        text = "\n".join(buffer).strip()
        if not text:
            return
        chunk_id = f"{policy.policy_id}:{current_section}:{len(chunks)+1}"
        chunks.append(
            PolicyChunk(
                chunk_id=chunk_id,
                owner_id=policy.owner_id,
                pet_id=policy.pet_id,
                policy_id=policy.policy_id,
                document_id=policy.source_document_id,
                section=current_section,
                page=1,
                text=text,
                source_path=policy.source_path,
            )
        )

    for raw_line in markdown.splitlines():
        line = raw_line.rstrip()
        if line.startswith("#"):
            flush()
            buffer = []
            current_section = line.lstrip("#").strip() or current_section
            continue
        buffer.append(line)
        if len(" ".join(buffer)) >= 500:
            flush()
            buffer = []
    flush()
    return chunks
