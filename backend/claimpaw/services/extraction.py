"""Structured extraction and Pydantic validation with provenance."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

from claimpaw.schemas.common import Provenance, UncertaintyFlag
from claimpaw.schemas.document import (
    DocumentType,
    ExtractedClaimDecision,
    ExtractedEob,
    ExtractedInvoiceFields,
    ExtractedMedicalRecord,
    ExtractedPolicyFields,
    ExtractionResult,
    PageText,
    StoredDocument,
)
from claimpaw.schemas.invoice import Invoice, InvoiceLineItem
from claimpaw.security.sanitize import treat_as_untrusted_text

LINE_ITEM = re.compile(
    r"^(L\d+)\s*\|\s*(.+?)\s*\|\s*([A-Za-z_]+)\s*\|\s*\$?([0-9]+(?:\.[0-9]{2})?)\s*$"
)
MONEY = re.compile(r"\$?([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)")


def _joined(pages: list[PageText]) -> str:
    return "\n".join(page.text for page in pages)


def _field(text: str, label: str) -> str | None:
    pattern = re.compile(rf"{re.escape(label)}\s*:\s*(.+)", re.IGNORECASE)
    match = pattern.search(text)
    if not match:
        return None
    return match.group(1).strip()


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def _parse_money(value: str | None) -> Decimal | None:
    if not value:
        return None
    match = MONEY.search(value.replace(",", ""))
    if not match:
        return None
    try:
        return Decimal(match.group(1))
    except InvalidOperation:
        return None


def _page_for(pages: list[PageText], needle: str) -> PageText:
    lowered = needle.lower()
    for page in pages:
        if lowered in page.text.lower():
            return page
    return pages[0]


def _flag_missing(flags: list[UncertaintyFlag], field: str, value) -> None:
    if value in (None, "", []):
        flags.append(
            UncertaintyFlag(
                field=field,
                reason=f"{field} was not found in the source document.",
                severity="error",
            )
        )


def extract_invoice_fields(pages: list[PageText]) -> tuple[ExtractedInvoiceFields, list[UncertaintyFlag]]:
    text = _joined(pages)
    flags: list[UncertaintyFlag] = []
    fields = ExtractedInvoiceFields(
        invoice_id=_field(text, "Invoice ID"),
        pet_id=_field(text, "Pet ID"),
        pet_name=_field(text, "Pet Name"),
        clinic_name=_field(text, "Clinic"),
        clinic_phone=_field(text, "Clinic Phone"),
        invoice_number=_field(text, "Invoice Number"),
        date_of_service=_parse_date(_field(text, "Date of Service")),
        invoice_total=_parse_money(_field(text, "Invoice Total")),
    )
    for raw_line in text.splitlines():
        match = LINE_ITEM.match(raw_line.strip())
        if match:
            fields.line_items.append(
                {
                    "line_id": match.group(1),
                    "description": match.group(2).strip(),
                    "category": match.group(3).strip().lower(),
                    "amount": match.group(4),
                }
            )
    for name in ("clinic_name", "invoice_number", "date_of_service", "invoice_total", "pet_name"):
        _flag_missing(flags, name, getattr(fields, name))
    if not fields.line_items:
        flags.append(
            UncertaintyFlag(
                field="line_items",
                reason="No itemized charges were found.",
                severity="error",
            )
        )
    if _field(text, "Date of Service") and fields.date_of_service is None:
        flags.append(
            UncertaintyFlag(
                field="date_of_service",
                reason="Date of service was present but could not be parsed.",
                severity="error",
            )
        )
    return fields, flags


def validate_invoice(
    fields: ExtractedInvoiceFields,
    document: StoredDocument,
    owner_id: str,
    pages: list[PageText],
    flags: list[UncertaintyFlag],
) -> Invoice | None:
    if any(flag.severity == "error" for flag in flags):
        return None
    assert fields.clinic_name and fields.invoice_number and fields.date_of_service and fields.invoice_total
    line_items = []
    for item in fields.line_items:
        page = _page_for(pages, item["description"])
        line_items.append(
            InvoiceLineItem(
                line_id=item["line_id"],
                description=item["description"],
                category=item["category"],
                amount=Decimal(item["amount"]),
                provenance=Provenance(
                    document_id=document.document_id,
                    document_type=document.document_type.value,
                    source_path=document.storage_path,
                    page=page.page,
                    excerpt=item["description"],
                ),
            )
        )
    invoice = Invoice(
        invoice_id=fields.invoice_id or document.document_id,
        owner_id=owner_id,
        pet_id=fields.pet_id or document.pet_id,
        pet_name=fields.pet_name,
        clinic_name=fields.clinic_name,
        clinic_phone=fields.clinic_phone,
        invoice_number=fields.invoice_number,
        date_of_service=fields.date_of_service,
        line_items=line_items,
        invoice_total=fields.invoice_total,
        provenance=Provenance(
            document_id=document.document_id,
            document_type=document.document_type.value,
            source_path=document.storage_path,
            page=1,
        ),
        embedded_untrusted_text=_joined(pages),
    )
    flags.extend(invoice.uncertainty_flags)
    return invoice


def extract_policy_fields(pages: list[PageText]) -> tuple[ExtractedPolicyFields, list[UncertaintyFlag]]:
    text = _joined(pages)
    flags: list[UncertaintyFlag] = []
    percentage_raw = _field(text, "Reimbursement Percentage")
    percentage = None
    if percentage_raw:
        cleaned = percentage_raw.replace("%", "").strip()
        try:
            value = Decimal(cleaned)
            percentage = (value / Decimal("100") if value > 1 else value).quantize(Decimal("0.01"))
        except InvalidOperation:
            flags.append(
                UncertaintyFlag(
                    field="reimbursement_percentage",
                    reason="Reimbursement percentage could not be parsed.",
                    severity="error",
                )
            )
    fields = ExtractedPolicyFields(
        policy_id=_field(text, "Policy ID"),
        pet_id=_field(text, "Pet ID"),
        insurer_name=_field(text, "Insurer"),
        plan_name=_field(text, "Plan"),
        policy_number=_field(text, "Policy Number"),
        effective_date=_parse_date(_field(text, "Effective Date")),
        expiration_date=_parse_date(_field(text, "Expiration Date")),
        annual_deductible=_parse_money(_field(text, "Annual Deductible")),
        reimbursement_percentage=percentage,
        annual_coverage_limit=_parse_money(_field(text, "Annual Coverage Limit")),
        exclusions=[line[2:].strip() for line in text.splitlines() if line.strip().startswith("- EXCL:")],
        waiting_periods=[line[2:].strip() for line in text.splitlines() if line.strip().startswith("- WAIT:")],
        required_claim_documents=[
            item.strip()
            for item in (_field(text, "Required Claim Documents") or "").split(",")
            if item.strip()
        ],
    )
    for name in (
        "insurer_name",
        "plan_name",
        "policy_number",
        "effective_date",
        "expiration_date",
        "annual_deductible",
        "reimbursement_percentage",
        "annual_coverage_limit",
    ):
        _flag_missing(flags, name, getattr(fields, name))
    return fields, flags


def extract_medical_record(pages: list[PageText]) -> tuple[ExtractedMedicalRecord, list[UncertaintyFlag]]:
    text = _joined(pages)
    flags: list[UncertaintyFlag] = []
    record = ExtractedMedicalRecord(
        pet_name=_field(text, "Pet Name"),
        pet_id=_field(text, "Pet ID"),
        clinic_name=_field(text, "Clinic"),
        date_of_service=_parse_date(_field(text, "Date of Service")),
        visit_reason=_field(text, "Visit Reason"),
        documented_findings=[
            line[2:].strip() for line in text.splitlines() if line.strip().startswith("- FINDING:")
        ],
        treatments_documented=[
            line[2:].strip() for line in text.splitlines() if line.strip().startswith("- TREATMENT:")
        ],
    )
    for name in ("pet_name", "clinic_name", "date_of_service"):
        _flag_missing(flags, name, getattr(record, name))
    return record, flags


def extract_eob(pages: list[PageText]) -> tuple[ExtractedEob, list[UncertaintyFlag]]:
    text = _joined(pages)
    flags: list[UncertaintyFlag] = []
    eob = ExtractedEob(
        claim_number=_field(text, "Claim Number"),
        pet_name=_field(text, "Pet Name"),
        date_of_service=_parse_date(_field(text, "Date of Service")),
        billed_amount=_parse_money(_field(text, "Billed Amount")),
        allowed_amount=_parse_money(_field(text, "Allowed Amount")),
        paid_amount=_parse_money(_field(text, "Paid Amount")),
        denial_reasons=[
            line[2:].strip() for line in text.splitlines() if line.strip().startswith("- DENIAL:")
        ],
    )
    for name in ("claim_number", "billed_amount", "paid_amount"):
        _flag_missing(flags, name, getattr(eob, name))
    return eob, flags


def extract_claim_decision(pages: list[PageText]) -> tuple[ExtractedClaimDecision, list[UncertaintyFlag]]:
    text = _joined(pages)
    flags: list[UncertaintyFlag] = []
    decision = ExtractedClaimDecision(
        claim_number=_field(text, "Claim Number"),
        decision=_field(text, "Decision"),
        decision_date=_parse_date(_field(text, "Decision Date")),
        paid_amount=_parse_money(_field(text, "Paid Amount")),
        notes=_field(text, "Notes"),
    )
    for name in ("claim_number", "decision", "decision_date"):
        _flag_missing(flags, name, getattr(decision, name))
    return decision, flags


def extract_document(document: StoredDocument, pages: list[PageText]) -> ExtractionResult:
    flags: list[UncertaintyFlag] = []
    structured: dict
    validated_invoice = None
    if document.document_type == DocumentType.VETERINARY_INVOICE:
        fields, flags = extract_invoice_fields(pages)
        structured = fields.model_dump(mode="json")
        validated_invoice = validate_invoice(fields, document, document.owner_id, pages, flags)
    elif document.document_type == DocumentType.INSURANCE_POLICY:
        fields, flags = extract_policy_fields(pages)
        structured = fields.model_dump(mode="json")
    elif document.document_type == DocumentType.MEDICAL_RECORD:
        fields, flags = extract_medical_record(pages)
        structured = fields.model_dump(mode="json")
    elif document.document_type == DocumentType.EXPLANATION_OF_BENEFITS:
        fields, flags = extract_eob(pages)
        structured = fields.model_dump(mode="json")
    else:
        fields, flags = extract_claim_decision(pages)
        structured = fields.model_dump(mode="json")

    raw_text = _joined(pages)
    return ExtractionResult(
        document_id=document.document_id,
        owner_id=document.owner_id,
        document_type=document.document_type,
        extractor="local_pdf_text",
        pages=pages,
        structured=structured,
        validated_invoice=validated_invoice,
        uncertainty_flags=flags,
        untrusted_text=treat_as_untrusted_text(raw_text) or "",
        extracted_at=datetime.now(timezone.utc),
    )
