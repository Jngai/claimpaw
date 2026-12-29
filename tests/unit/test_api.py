from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from claimpaw.api.app import create_app
from claimpaw.api.sessions import SessionStore
from claimpaw.repositories.document_store import DocumentStore
from claimpaw.repositories.sample_store import SampleStore
from claimpaw.repositories.workflow_store import WorkflowStore


def _client(tmp_path: Path) -> TestClient:
    app = create_app(
        sample_store=SampleStore(),
        document_store=DocumentStore(root=tmp_path / "documents"),
        workflow_store=WorkflowStore(root=tmp_path / "workflows"),
        session_store=SessionStore(),
    )
    return TestClient(app)


def test_health_does_not_require_session(tmp_path: Path) -> None:
    client = _client(tmp_path)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["phase"] == 6
    assert response.json()["submits_claims"] is False


def test_agentcore_ping_and_invocations_stay_offline(tmp_path: Path) -> None:
    client = _client(tmp_path)
    ping = client.get("/ping")
    assert ping.status_code == 200
    assert ping.json() == {"status": "Healthy"}

    idle = client.post("/invocations", json={"prompt": "hello"})
    assert idle.status_code == 200
    assert idle.json()["submits_claims"] is False

    investigated = client.post(
        "/invocations",
        json={"invoice_id": "INV-MAPLE-WELLNESS-001", "owner_id": "owner-alex-rivera"},
    )
    assert investigated.status_code == 200
    payload = investigated.json()
    assert payload["submits_claims"] is False
    assert payload["response"]["reimbursement"]["estimated_reimbursement"] == "64.00"


def test_pets_require_session(tmp_path: Path) -> None:
    client = _client(tmp_path)
    assert client.get("/api/pets").status_code == 401


def test_owner_session_lists_only_owned_pets(tmp_path: Path) -> None:
    client = _client(tmp_path)
    signed_in = client.post("/api/session", json={"owner_id": "owner-alex-rivera"})
    assert signed_in.status_code == 200
    pets = client.get("/api/pets").json()
    names = {pet["name"] for pet in pets}
    assert names == {"Maple", "Pixel"}
    denied = client.get("/api/pets/pet-nori")
    assert denied.status_code == 403


def test_investigation_returns_progress_and_persists_package(tmp_path: Path) -> None:
    client = _client(tmp_path)
    client.post("/api/session", json={"owner_id": "owner-alex-rivera"})
    result = client.post(
        "/api/investigations",
        json={"invoice_id": "INV-MAPLE-WELLNESS-001", "mode": "offline"},
    )
    assert result.status_code == 200
    payload = result.json()
    assert payload["reimbursement"]["estimated_reimbursement"] == "64.00"
    assert payload["approval_request"]["submitted_to_insurer"] is False
    assert [step["tool_name"] for step in payload["steps"]][-1] == "request_human_approval"
    packages = client.get("/api/packages").json()
    assert packages
    package_id = payload["claim_package"]["package_id"]
    decision = client.post(f"/api/packages/{package_id}/approve", json={"note": "Owner reviewed"})
    assert decision.status_code == 200
    assert decision.json()["submitted_to_insurer"] is False
    assert decision.json()["status"] == "approved_for_owner_submission"


def test_other_owner_cannot_read_package(tmp_path: Path) -> None:
    alex = _client(tmp_path)
    alex.post("/api/session", json={"owner_id": "owner-alex-rivera"})
    investigation = alex.post(
        "/api/investigations",
        json={"invoice_id": "INV-MAPLE-WELLNESS-001", "mode": "offline"},
    ).json()
    package_id = investigation["claim_package"]["package_id"]

    jordan = _client(tmp_path)
    jordan.post("/api/session", json={"owner_id": "owner-jordan-lee"})
    denied = jordan.get(f"/api/packages/{package_id}")
    assert denied.status_code == 403


def test_policy_question_returns_citations(tmp_path: Path) -> None:
    client = _client(tmp_path)
    client.post("/api/session", json={"owner_id": "owner-alex-rivera"})
    response = client.post(
        "/api/rag/ask",
        json={
            "policy_id": "POL-MAPLE-GOLD",
            "question": "Does my policy mention coverage for dental procedures?",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["policy_evidence"]
    assert "dental" in " ".join(item["quote"].lower() for item in payload["policy_evidence"])
