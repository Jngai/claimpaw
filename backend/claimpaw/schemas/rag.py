"""RAG chunk, retrieval, answer, and evaluation schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from claimpaw.schemas.common import Citation


class PolicyChunk(BaseModel):
    chunk_id: str
    owner_id: str
    pet_id: str
    policy_id: str
    document_id: str
    section: str
    page: int = 1
    text: str
    source_path: str
    embedding: list[float] = Field(default_factory=list)


class RetrievalHit(BaseModel):
    chunk_id: str
    score: float
    citation: Citation
    owner_id: str
    pet_id: str
    policy_id: str


class PolicyAnswer(BaseModel):
    question: str
    owner_id: str
    policy_id: str
    pet_id: str
    policy_evidence: list[Citation]
    interpretation: str
    insufficient_evidence: bool = False
    disclaimer: str = (
        "Quoted passages are policy text. The interpretation is not an insurer "
        "coverage determination and does not guarantee claim approval."
    )


class RetrievalScenarioResult(BaseModel):
    scenario_id: str
    question: str
    passed: bool
    expected_terms: list[str]
    retrieved_chunk_ids: list[str]
    citation_ok: bool
    isolation_ok: bool
    detail: str


class RetrievalEvalReport(BaseModel):
    scenario_count: int
    passed: int
    failed: int
    hit_rate: float
    citation_accuracy: float
    isolation_accuracy: float
    results: list[RetrievalScenarioResult]
