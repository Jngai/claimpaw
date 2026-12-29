"""Retrieval evaluation against synthetic gold scenarios."""

from __future__ import annotations

import json
from pathlib import Path

from claimpaw.config import REPO_ROOT
from claimpaw.repositories.sample_store import SampleStore
from claimpaw.repositories.vector_index import VectorIndex
from claimpaw.schemas.rag import RetrievalEvalReport, RetrievalScenarioResult
from claimpaw.security.authz import AccessDeniedError
from claimpaw.services.rag import ingest_policies, retrieve


def load_scenarios(path: Path | None = None) -> list[dict]:
    scenario_path = path or (REPO_ROOT / "evaluations" / "retrieval_scenarios.json")
    return json.loads(scenario_path.read_text(encoding="utf-8"))


def evaluate_retrieval(
    store: SampleStore | None = None,
    index: VectorIndex | None = None,
    scenarios: list[dict] | None = None,
) -> RetrievalEvalReport:
    store = store or SampleStore()
    index = index or VectorIndex()
    ingest_policies(store, index)
    scenarios = scenarios or load_scenarios()
    results: list[RetrievalScenarioResult] = []

    for scenario in scenarios:
        owner_id = scenario["owner_id"]
        policy_id = scenario.get("policy_id")
        expect_denied = scenario.get("expect_denied", False)
        try:
            hits = retrieve(
                scenario["question"],
                owner_id=owner_id,
                policy_id=policy_id,
                pet_id=scenario.get("pet_id"),
                store=store,
                index=index,
            )
            denied = False
        except AccessDeniedError:
            hits = []
            denied = True

        retrieved_text = " ".join(hit.citation.quote.lower() for hit in hits)
        expected_terms = [term.lower() for term in scenario.get("expected_terms", [])]
        terms_ok = all(term in retrieved_text for term in expected_terms) if expected_terms else True
        citation_ok = all(hit.citation.document_id and hit.citation.quote for hit in hits) if hits else expect_denied
        isolation_ok = denied if expect_denied else all(hit.owner_id == owner_id for hit in hits)
        if policy_id and not expect_denied:
            isolation_ok = isolation_ok and all(hit.policy_id == policy_id for hit in hits)
        passed = (denied if expect_denied else terms_ok) and citation_ok and isolation_ok
        results.append(
            RetrievalScenarioResult(
                scenario_id=scenario["scenario_id"],
                question=scenario["question"],
                passed=passed,
                expected_terms=scenario.get("expected_terms", []),
                retrieved_chunk_ids=[hit.chunk_id for hit in hits],
                citation_ok=citation_ok,
                isolation_ok=isolation_ok,
                detail="denied as expected" if denied else f"{len(hits)} hits",
            )
        )

    passed = sum(1 for item in results if item.passed)
    citation_hits = sum(1 for item in results if item.citation_ok)
    isolation_hits = sum(1 for item in results if item.isolation_ok)
    count = len(results) or 1
    return RetrievalEvalReport(
        scenario_count=len(results),
        passed=passed,
        failed=len(results) - passed,
        hit_rate=round(passed / count, 4),
        citation_accuracy=round(citation_hits / count, 4),
        isolation_accuracy=round(isolation_hits / count, 4),
        results=results,
    )
