from __future__ import annotations

import json
from pathlib import Path

import pytest

from claimpaw.repositories.sample_store import SampleStore
from claimpaw.repositories.vector_index import VectorIndex
from claimpaw.security.authz import AccessDeniedError
from claimpaw.services.aws_kb import KnowledgeBaseDisabledError, retrieve_from_knowledge_base
from claimpaw.services.embeddings import embed_titan
from claimpaw.services.rag import answer_policy_question, ingest_policies, retrieve
from claimpaw.services.rag_eval import evaluate_retrieval, load_scenarios
from claimpaw.tools.application_tools import InvestigationContext, build_application_tools


OWNER = "owner-alex-rivera"


@pytest.fixture
def index(tmp_path: Path) -> VectorIndex:
    vector_index = VectorIndex(path=tmp_path / "policy_index.json")
    ingest_policies(SampleStore(), vector_index)
    return vector_index


def test_ingest_creates_owner_scoped_chunks(index: VectorIndex) -> None:
    assert index.chunks
    alex_chunks = index.filter(owner_id=OWNER)
    jordan_chunks = index.filter(owner_id="owner-jordan-lee")
    assert alex_chunks
    assert jordan_chunks
    assert all(chunk.owner_id == OWNER for chunk in alex_chunks)


def test_dental_retrieval_returns_gold_policy_citations(index: VectorIndex) -> None:
    hits = retrieve(
        "Does my policy mention coverage for dental procedures?",
        owner_id=OWNER,
        policy_id="POL-MAPLE-GOLD",
        index=index,
    )
    assert hits
    joined = " ".join(hit.citation.quote.lower() for hit in hits)
    assert "dental" in joined
    assert all(hit.policy_id == "POL-MAPLE-GOLD" for hit in hits)
    assert all(hit.citation.source_path.endswith("northstar-gold-complete.md") for hit in hits)


def test_basic_plan_dental_question_retrieves_exclusion(index: VectorIndex) -> None:
    hits = retrieve(
        "What exclusions apply to dental cleaning?",
        owner_id=OWNER,
        policy_id="POL-PIXEL-BASIC",
        index=index,
    )
    joined = " ".join(hit.citation.quote.lower() for hit in hits)
    assert "dental" in joined
    assert "excluded" in joined


def test_policy_answer_separates_evidence_from_interpretation(index: VectorIndex) -> None:
    answer = answer_policy_question(
        "What is my documented annual deductible?",
        owner_id=OWNER,
        policy_id="POL-MAPLE-GOLD",
        index=index,
    )
    assert answer.policy_evidence
    assert "250" in " ".join(item.quote for item in answer.policy_evidence)
    assert "not a promise of reimbursement" in answer.interpretation
    assert "does not guarantee" in answer.disclaimer


def test_cannot_retrieve_another_owners_policy(index: VectorIndex) -> None:
    with pytest.raises(AccessDeniedError):
        retrieve(
            "What is the annual deductible?",
            owner_id=OWNER,
            policy_id="POL-NORI-PLUS",
            index=index,
        )


def test_retrieval_evaluation_reports_measured_results(index: VectorIndex) -> None:
    report = evaluate_retrieval(SampleStore(), index, load_scenarios())
    assert report.scenario_count == 8
    assert report.passed + report.failed == 8
    assert report.isolation_accuracy == 1.0
    # Record the measured hit rate rather than inventing a target.
    assert 0.0 <= report.hit_rate <= 1.0
    failed = [item.scenario_id for item in report.results if not item.passed]
    assert failed == [], f"Retrieval failures: {failed}; report={report.model_dump()}"


def test_paid_rag_adapters_stay_disabled_by_default() -> None:
    with pytest.raises(RuntimeError, match="Bedrock embeddings are disabled"):
        embed_titan("dental coverage")
    with pytest.raises(KnowledgeBaseDisabledError):
        retrieve_from_knowledge_base("dental coverage")


def test_search_tool_returns_cited_rag_passages() -> None:
    ctx = InvestigationContext(owner_id=OWNER, store=SampleStore(), invoice_id="INV-MAPLE-WELLNESS-001")
    tools = {item.__name__: item for item in build_application_tools(ctx)}
    payload = json.loads(tools["search_policy_documents"]("POL-MAPLE-GOLD", "dental procedures"))
    assert payload["passages"]
    assert any("dental" in item["quote"].lower() for item in payload["passages"])
    assert all(item["chunk_id"].startswith("POL-MAPLE-GOLD:") for item in payload["passages"])
