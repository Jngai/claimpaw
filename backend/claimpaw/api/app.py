"""FastAPI application for the ClaimPaw dashboard."""

from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from claimpaw.agents.investigator import run_offline_investigation
from claimpaw.api.sessions import DEMO_OWNERS, SESSION_COOKIE, SessionStore, cookie_secure
from claimpaw.config import cors_origins
from claimpaw.repositories.document_store import DocumentStore
from claimpaw.repositories.sample_store import RecordNotFoundError, SampleStore
from claimpaw.repositories.workflow_store import WorkflowStore
from claimpaw.schemas.document import DocumentType
from claimpaw.security.authz import AccessDeniedError
from claimpaw.services.documents import extract_stored_document, upload_pdf
from claimpaw.services.pdf_text import InvalidPdfError
from claimpaw.services.rag import answer_policy_question
from claimpaw.services.reimbursement import calculate_estimated_reimbursement


class SessionRequest(BaseModel):
    owner_id: str


class InvestigationRequest(BaseModel):
    invoice_id: str
    mode: str = "offline"


class PackageDecisionRequest(BaseModel):
    note: str | None = None


class PolicyQuestionRequest(BaseModel):
    policy_id: str
    question: str = Field(min_length=3)


class InvocationRequest(BaseModel):
    prompt: str | None = None
    invoice_id: str | None = None
    owner_id: str | None = None


def create_app(
    *,
    sample_store: SampleStore | None = None,
    document_store: DocumentStore | None = None,
    workflow_store: WorkflowStore | None = None,
    session_store: SessionStore | None = None,
) -> FastAPI:
    store = sample_store or SampleStore()
    documents = document_store or DocumentStore()
    workflows = workflow_store or WorkflowStore()
    sessions = session_store or SessionStore()

    app = FastAPI(
        title="ClaimPaw API",
        description="Local claims-preparation API. It never submits claims to an insurer.",
        version="0.6.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def current_owner(claimpaw_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> str:
        record = sessions.get(claimpaw_session)
        if record is None:
            raise HTTPException(status_code=401, detail="Sign in with a demo owner session.")
        return record.owner_id

    def http_error(exc: Exception) -> HTTPException:
        if isinstance(exc, AccessDeniedError):
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(exc, (RecordNotFoundError, FileNotFoundError, KeyError)):
            return HTTPException(status_code=404, detail=str(exc))
        if isinstance(exc, (InvalidPdfError, ValueError)):
            return HTTPException(status_code=400, detail=str(exc))
        return HTTPException(status_code=500, detail="Unexpected server error.")

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "phase": 6, "submits_claims": False}

    @app.get("/ping")
    def ping() -> dict:
        return {"status": "Healthy"}

    @app.post("/invocations")
    def invocations(payload: InvocationRequest) -> dict:
        if not payload.invoice_id or not payload.owner_id:
            return {
                "status": "success",
                "response": (
                    "ClaimPaw AgentCore runtime is healthy. Provide invoice_id and owner_id "
                    "to run an offline investigation. Claims are never submitted."
                ),
                "submits_claims": False,
            }
        try:
            store.get_invoice(payload.invoice_id, payload.owner_id)
            result = run_offline_investigation(
                payload.invoice_id,
                payload.owner_id,
                store=store,
                document_store=documents,
                workflow_store=workflows,
            )
        except (AccessDeniedError, RecordNotFoundError) as exc:
            raise http_error(exc) from exc
        return {
            "status": "success",
            "response": result.model_dump(mode="json"),
            "submits_claims": False,
        }

    @app.get("/api/owners")
    def list_owners() -> list[dict]:
        return list(DEMO_OWNERS.values())

    @app.post("/api/session")
    def create_session(payload: SessionRequest, response: Response) -> dict:
        try:
            record = sessions.create(payload.owner_id)
        except KeyError as exc:
            raise HTTPException(status_code=400, detail="Unknown demo owner.") from exc
        response.set_cookie(
            SESSION_COOKIE,
            record.token,
            httponly=True,
            samesite="lax",
            secure=cookie_secure(),
            path="/",
        )
        return DEMO_OWNERS[record.owner_id]

    @app.get("/api/session")
    def read_session(owner_id: str = Depends(current_owner)) -> dict:
        return DEMO_OWNERS[owner_id]

    @app.delete("/api/session")
    def delete_session(
        response: Response,
        claimpaw_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
    ) -> dict:
        sessions.delete(claimpaw_session)
        response.delete_cookie(SESSION_COOKIE, path="/")
        return {"signed_out": True}

    @app.get("/api/pets")
    def list_pets(owner_id: str = Depends(current_owner)) -> list[dict]:
        return [pet.model_dump(mode="json") for pet in store.list_pets(owner_id)]

    @app.get("/api/pets/{pet_id}")
    def get_pet(pet_id: str, owner_id: str = Depends(current_owner)) -> dict:
        try:
            pet = store.get_pet(pet_id, owner_id)
            policy = store.get_policy_for_pet(pet_id, owner_id)
            history = store.get_claim_history(pet_id, owner_id)
        except (AccessDeniedError, RecordNotFoundError) as exc:
            raise http_error(exc) from exc
        return {
            "pet": pet.model_dump(mode="json"),
            "policy": policy.model_dump(mode="json"),
            "claim_history": [item.model_dump(mode="json") for item in history],
        }

    @app.get("/api/invoices")
    def list_invoices(owner_id: str = Depends(current_owner)) -> list[dict]:
        return [invoice.model_dump(mode="json") for invoice in store.list_invoices(owner_id)]

    @app.get("/api/invoices/{invoice_id}")
    def get_invoice(invoice_id: str, owner_id: str = Depends(current_owner)) -> dict:
        try:
            invoice = store.get_invoice(invoice_id, owner_id)
        except (AccessDeniedError, RecordNotFoundError) as exc:
            raise http_error(exc) from exc
        return invoice.model_dump(mode="json")

    @app.post("/api/invoices/{invoice_id}/calculate")
    def calculate_invoice(invoice_id: str, owner_id: str = Depends(current_owner)) -> dict:
        try:
            invoice = store.get_invoice(invoice_id, owner_id)
            if not invoice.pet_id:
                raise RecordNotFoundError(f"Invoice {invoice_id} has no pet id.")
            policy = store.get_policy_for_pet(invoice.pet_id, owner_id)
            result = calculate_estimated_reimbursement(invoice, policy)
        except (AccessDeniedError, RecordNotFoundError) as exc:
            raise http_error(exc) from exc
        return result.model_dump(mode="json")

    @app.get("/api/documents")
    def list_documents(owner_id: str = Depends(current_owner)) -> list[dict]:
        return [item.model_dump(mode="json") for item in documents.list_documents(owner_id)]

    @app.post("/api/documents")
    async def upload_document(
        file: UploadFile = File(...),
        document_type: str = Form(...),
        pet_id: str | None = Form(default=None),
        owner_id: str = Depends(current_owner),
    ) -> dict:
        suffix = Path(file.filename or "upload.pdf").suffix or ".pdf"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
            handle.write(await file.read())
            temp_path = Path(handle.name)
        try:
            if pet_id:
                store.get_pet(pet_id, owner_id)
            record = upload_pdf(
                owner_id=owner_id,
                source_path=temp_path,
                document_type=DocumentType(document_type),
                pet_id=pet_id,
                store=documents,
            )
        except (AccessDeniedError, RecordNotFoundError, InvalidPdfError, ValueError) as exc:
            raise http_error(exc) from exc
        finally:
            temp_path.unlink(missing_ok=True)
        return record.model_dump(mode="json")

    @app.post("/api/documents/{document_id}/extract")
    def extract_document(document_id: str, owner_id: str = Depends(current_owner)) -> dict:
        try:
            result = extract_stored_document(document_id, owner_id, store=documents)
        except (AccessDeniedError, FileNotFoundError, InvalidPdfError) as exc:
            raise http_error(exc) from exc
        payload = result.model_dump(mode="json")
        payload["untrusted_text"] = result.untrusted_text
        return payload

    @app.post("/api/investigations")
    def create_investigation(
        payload: InvestigationRequest,
        owner_id: str = Depends(current_owner),
    ) -> dict:
        if payload.mode != "offline":
            raise HTTPException(
                status_code=400,
                detail="The dashboard currently runs offline investigations. Live Bedrock mode stays opt-in on the CLI.",
            )
        try:
            store.get_invoice(payload.invoice_id, owner_id)
            result = run_offline_investigation(
                payload.invoice_id,
                owner_id,
                store=store,
                document_store=documents,
                workflow_store=workflows,
            )
        except (AccessDeniedError, RecordNotFoundError) as exc:
            raise http_error(exc) from exc
        return result.model_dump(mode="json")

    @app.get("/api/packages")
    def list_packages(owner_id: str = Depends(current_owner)) -> list[dict]:
        return workflows.list_packages(owner_id)

    @app.get("/api/packages/{package_id}")
    def get_package(package_id: str, owner_id: str = Depends(current_owner)) -> dict:
        try:
            return {
                "package": workflows.get_package(package_id, owner_id),
                "approval": workflows.get_approval(package_id, owner_id),
            }
        except (AccessDeniedError, FileNotFoundError) as exc:
            raise http_error(exc) from exc

    @app.post("/api/packages/{package_id}/approve")
    def approve_package(
        package_id: str,
        payload: PackageDecisionRequest,
        owner_id: str = Depends(current_owner),
    ) -> dict:
        try:
            decision = workflows.decide(package_id, owner_id, approved=True, note=payload.note)
        except (AccessDeniedError, FileNotFoundError) as exc:
            raise http_error(exc) from exc
        decision["submitted_to_insurer"] = False
        return decision

    @app.post("/api/packages/{package_id}/reject")
    def reject_package(
        package_id: str,
        payload: PackageDecisionRequest,
        owner_id: str = Depends(current_owner),
    ) -> dict:
        try:
            decision = workflows.decide(package_id, owner_id, approved=False, note=payload.note)
        except (AccessDeniedError, FileNotFoundError) as exc:
            raise http_error(exc) from exc
        decision["submitted_to_insurer"] = False
        return decision

    @app.post("/api/rag/ask")
    def ask_policy(payload: PolicyQuestionRequest, owner_id: str = Depends(current_owner)) -> dict:
        try:
            answer = answer_policy_question(
                payload.question,
                owner_id=owner_id,
                policy_id=payload.policy_id,
                store=store,
            )
        except (AccessDeniedError, RecordNotFoundError) as exc:
            raise http_error(exc) from exc
        return answer.model_dump(mode="json")

    return app


app = create_app()
