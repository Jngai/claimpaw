"""Load synthetic Phase 1 data from local JSON files."""

from __future__ import annotations

import json
from pathlib import Path

from claimpaw.config import data_dir
from claimpaw.schemas.claim import ClaimHistoryItem
from claimpaw.schemas.invoice import Invoice
from claimpaw.schemas.pet import PetProfile
from claimpaw.schemas.policy import InsurancePolicy
from claimpaw.security.authz import AccessDeniedError, require_owner


class RecordNotFoundError(LookupError):
    """Raised when a requested synthetic record does not exist."""


class SampleStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or data_dir()
        self.pets = self._load_models("pets.json", PetProfile)
        self.policies = self._load_models("policies/policies.json", InsurancePolicy)
        self.invoices = self._load_models("invoices/invoices.json", Invoice)
        self.claims = self._load_models("claims.json", ClaimHistoryItem)
        self.policy_texts = self._load_policy_texts()

    def _load_json(self, relative: str) -> list[dict] | dict:
        path = self.root / relative
        if not path.exists():
            raise FileNotFoundError(f"Sample data file not found: {path}")
        return json.loads(path.read_text(encoding="utf-8"))

    def _load_models(self, relative: str, model):
        payload = self._load_json(relative)
        if not isinstance(payload, list):
            raise ValueError(f"{relative} must contain a JSON list")
        return [model.model_validate(item) for item in payload]

    def _load_policy_texts(self) -> dict[str, str]:
        texts: dict[str, str] = {}
        folder = self.root / "policies"
        for path in folder.glob("*.md"):
            texts[path.stem] = path.read_text(encoding="utf-8")
        return texts

    def list_pets(self, owner_id: str) -> list[PetProfile]:
        return [pet for pet in self.pets if pet.owner_id == owner_id]

    def get_pet(self, pet_id: str, owner_id: str) -> PetProfile:
        for pet in self.pets:
            if pet.pet_id == pet_id:
                require_owner(pet.owner_id, owner_id, f"pet {pet_id}")
                return pet
        raise RecordNotFoundError(f"Pet {pet_id} was not found.")

    def get_policy(self, policy_id: str, owner_id: str) -> InsurancePolicy:
        for policy in self.policies:
            if policy.policy_id == policy_id:
                require_owner(policy.owner_id, owner_id, f"policy {policy_id}")
                return policy
        raise RecordNotFoundError(f"Policy {policy_id} was not found.")

    def get_policy_for_pet(self, pet_id: str, owner_id: str) -> InsurancePolicy:
        pet = self.get_pet(pet_id, owner_id)
        if not pet.policy_ids:
            raise RecordNotFoundError(f"Pet {pet_id} has no associated policy.")
        return self.get_policy(pet.policy_ids[0], owner_id)

    def get_invoice(self, invoice_id: str, owner_id: str) -> Invoice:
        for invoice in self.invoices:
            if invoice.invoice_id == invoice_id:
                require_owner(invoice.owner_id, owner_id, f"invoice {invoice_id}")
                return invoice
        raise RecordNotFoundError(f"Invoice {invoice_id} was not found.")

    def list_invoices(self, owner_id: str) -> list[Invoice]:
        return [invoice for invoice in self.invoices if invoice.owner_id == owner_id]

    def get_claim_history(self, pet_id: str, owner_id: str) -> list[ClaimHistoryItem]:
        self.get_pet(pet_id, owner_id)
        return [
            claim
            for claim in self.claims
            if claim.owner_id == owner_id and claim.pet_id == pet_id
        ]

    def search_policy_text(self, policy_id: str, owner_id: str, query: str) -> list[dict]:
        policy = self.get_policy(policy_id, owner_id)
        text = self.policy_texts.get(policy.source_document_id, "")
        if not text:
            return []
        terms = [term.lower() for term in query.split() if len(term) > 2]
        paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
        hits: list[dict] = []
        for index, paragraph in enumerate(paragraphs, start=1):
            haystack = paragraph.lower()
            if not terms or any(term in haystack for term in terms):
                hits.append(
                    {
                        "document_id": policy.source_document_id,
                        "section": f"paragraph-{index}",
                        "page": 1,
                        "quote": paragraph[:500],
                        "source_path": policy.source_path,
                    }
                )
        return hits[:8]


def assert_record_visible(found_owner_id: str | None, requester_id: str) -> None:
    if found_owner_id is None:
        return
    if found_owner_id != requester_id:
        raise AccessDeniedError("Access denied.")
