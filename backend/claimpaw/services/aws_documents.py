"""Optional AWS document extractors. Disabled unless explicitly enabled.

These adapters call paid AWS APIs. They are not used by the default local path.
"""

from __future__ import annotations

from pathlib import Path

import boto3
from botocore.config import Config

from claimpaw.config import aws_document_extraction_enabled, aws_region


class AwsExtractionDisabledError(RuntimeError):
    """Raised when a paid AWS extractor is requested without opt-in."""


def _require_enabled() -> None:
    if not aws_document_extraction_enabled():
        raise AwsExtractionDisabledError(
            "AWS document extraction is disabled. Set CLAIMPAW_ENABLE_AWS_DOCUMENT_EXTRACTION=true "
            "only after approving Textract or Bedrock Data Automation charges."
        )


def analyze_expense_local_pdf(path: Path) -> dict:
    """Call Textract AnalyzeExpense with local PDF bytes.

    Sync AnalyzeExpense accepts a single document. Multi-page production workloads
    should use StartExpenseAnalysis with the document in S3.
    """
    _require_enabled()
    client = boto3.client(
        "textract",
        region_name=aws_region(),
        config=Config(retries={"max_attempts": 5, "mode": "adaptive"}),
    )
    response = client.analyze_expense(Document={"Bytes": path.read_bytes()})
    return {
        "extractor": "textract_analyze_expense",
        "page_count": response.get("DocumentMetadata", {}).get("Pages"),
        "expense_document_count": len(response.get("ExpenseDocuments", [])),
        "raw": response,
    }


def start_bda_job(*, input_s3_uri: str, output_s3_uri: str, profile_arn: str, project_arn: str) -> dict:
    """Start Bedrock Data Automation. Requires existing S3 objects and a BDA project."""
    _require_enabled()
    client = boto3.client(
        "bedrock-data-automation-runtime",
        region_name=aws_region(),
        config=Config(retries={"max_attempts": 5, "mode": "adaptive"}),
    )
    response = client.invoke_data_automation_async(
        inputConfiguration={"s3Uri": input_s3_uri},
        outputConfiguration={"s3Uri": output_s3_uri},
        dataAutomationProfileArn=profile_arn,
        dataAutomationConfiguration={"dataAutomationProjectArn": project_arn, "stage": "LIVE"},
    )
    return {"extractor": "bedrock_data_automation", "invocation_arn": response["invocationArn"]}
