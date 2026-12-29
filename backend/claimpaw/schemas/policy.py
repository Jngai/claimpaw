"""Insurance policy schemas."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field

from claimpaw.schemas.common import Citation, UncertaintyFlag


class CalculationOrder(str, Enum):
    DEDUCTIBLE_THEN_COINSURANCE = "deductible_then_coinsurance"
    COINSURANCE_THEN_DEDUCTIBLE = "coinsurance_then_deductible"


class PolicyExclusion(BaseModel):
    exclusion_id: str
    category: str
    description: str
    keywords: list[str] = Field(default_factory=list)
    citation: Citation


class WaitingPeriod(BaseModel):
    waiting_period_id: str
    category: str
    days: int
    description: str
    citation: Citation


class CoverageRule(BaseModel):
    rule_id: str
    category: str
    covered: bool
    description: str
    citation: Citation


class InsurancePolicy(BaseModel):
    policy_id: str
    owner_id: str
    pet_id: str
    insurer_name: str
    plan_name: str
    policy_number: str
    effective_date: date
    expiration_date: date
    annual_deductible: Decimal | None = None
    deductible_used: Decimal = Decimal("0.00")
    reimbursement_percentage: Decimal | None = None
    annual_coverage_limit: Decimal | None = None
    coverage_used: Decimal = Decimal("0.00")
    calculation_order: CalculationOrder = CalculationOrder.DEDUCTIBLE_THEN_COINSURANCE
    required_claim_documents: list[str] = Field(default_factory=list)
    exclusions: list[PolicyExclusion] = Field(default_factory=list)
    waiting_periods: list[WaitingPeriod] = Field(default_factory=list)
    coverage_rules: list[CoverageRule] = Field(default_factory=list)
    uncertainty_flags: list[UncertaintyFlag] = Field(default_factory=list)
    source_document_id: str
    source_path: str
    synthetic: bool = True
