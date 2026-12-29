# Phase 2 — document intelligence

## What was implemented

- Secure local PDF upload with type, size, and magic-byte checks
- Owner-isolated document storage under `.data/documents`
- Synthetic text-layer PDFs for invoices, policies, medical records, EOBs, and claim decisions
- Page-level text extraction and provenance
- Structured field extraction validated with Pydantic
- Missing or unreadable fields flagged instead of invented
- Invoice extraction wired into `extract_invoice_details` when an uploaded PDF has been extracted
- Optional Textract `AnalyzeExpense` and Bedrock Data Automation adapters, disabled by default

## How it works

1. `documents upload` stores the PDF under the current owner and writes metadata plus SHA-256.
2. `documents extract` reads each page with `pypdf`, parses labeled fields, and validates them.
3. Extracted text is wrapped as untrusted document content.
4. If a required field is missing, the invoice is not promoted to a validated `Invoice`.
5. AWS extractors raise unless `CLAIMPAW_ENABLE_AWS_DOCUMENT_EXTRACTION=true`.

Local extraction currently depends on text-layer PDFs with labeled fields. Scanned pages need Textract or BDA.

## Manual verification

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m claimpaw documents generate-samples
.\.venv\Scripts\python.exe -m claimpaw documents upload --file sample-data\pdfs\INV-MAPLE-WELLNESS-001.pdf --type veterinary_invoice --pet-id pet-maple
.\.venv\Scripts\python.exe -m claimpaw documents list
```

Copy the returned `document_id` into:

```powershell
.\.venv\Scripts\python.exe -m claimpaw documents extract --document-id DOC-xxxxxxxxxxxx
.\.venv\Scripts\python.exe -m claimpaw documents upload --file sample-data\pdfs\INV-MAPLE-INCOMPLETE-005.pdf --type veterinary_invoice
```

Do not run Textract unless you approve the charge:

```powershell
$env:CLAIMPAW_ENABLE_AWS_DOCUMENT_EXTRACTION="true"
.\.venv\Scripts\python.exe -m claimpaw documents textract-expense --document-id DOC-xxxxxxxxxxxx
```

## Remaining gaps

- Scanned/image-only PDFs are not handled by the local extractor.
- BDA requires S3 input/output and a project; those resources have not been created.
- FastAPI upload endpoints are available in Phase 5. Agent workflow persistence arrives in Phase 4.
- Knowledge Base ingestion of extracted policy text is Phase 3.
