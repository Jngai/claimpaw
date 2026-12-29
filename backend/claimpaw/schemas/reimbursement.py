"""Reimbursement calculation result schemas."""

from __future__ import annotations

from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field

from claimpaw.schemas.common import Citation, UncertaintyFlag


class ReimbursementStatus(str, Enum):
    ESTIMATED = "estimated"
    INDETERMINATE = "indeterminate"
    NOT_ELIGIBLE = "not_eligible"


class LineDecision(str, Enum):
    POTENTIALLY_ELIGIBLE = "potentially_eligible"
    POTENTIALLY_EXCLUDED = "potentially_excluded"
    INDETERMINATE = "indeterminate"


class LineItemAssessment(BaseModel):
    line_id: str
    description: str
    amount: Decimal
    decision: LineDecision
    reason: str
    citations: list[Citation] = Field(default_factory=list)


class ReimbursementResult(BaseModel):
    status: ReimbursementStatus
    invoice_id: str
    policy_id: str
    currency: str = "USD"
    invoice_total: Decimal
    potentially_eligible_total: Decimal
    potentially_excluded_total: Decimal
    remaining_deductible_before: Decimal | None = None
    deductible_applied: Decimal | None = None
    amount_after_deductible: Decimal | None = None
    reimbursement_percentage: Decimal | None = None
    amount_after_coinsurance: Decimal | None = None
    remaining_annual_limit_before: Decimal | None = None
    annual_limit_applied: Decimal | None = None
    estimated_reimbursement: Decimal | None = None
    calculation_order: str | None = None
    line_assessments: list[LineItemAssessment] = Field(default_factory=list)
    uncertainty_flags: list[UncertaintyFlag] = Field(default_factory=list)
    disclaimer: str = (
        "This is an estimate based on documented policy terms and extracted invoice "
        "data. It is not a coverage determination and does not guarantee insurer approval."
    )
