from __future__ import annotations

from decimal import Decimal

from claimpaw.repositories.sample_store import SampleStore
from claimpaw.schemas.reimbursement import LineDecision, ReimbursementStatus
from claimpaw.services.reimbursement import calculate_estimated_reimbursement


OWNER = "owner-alex-rivera"


def test_wellness_invoice_applies_remaining_deductible_and_coinsurance() -> None:
    store = SampleStore()
    invoice = store.get_invoice("INV-MAPLE-WELLNESS-001", OWNER)
    policy = store.get_policy("POL-MAPLE-GOLD", OWNER)
    result = calculate_estimated_reimbursement(invoice, policy)

    assert result.status == ReimbursementStatus.ESTIMATED
    assert result.potentially_eligible_total == Decimal("280.00")
    assert result.remaining_deductible_before == Decimal("200.00")
    assert result.deductible_applied == Decimal("200.00")
    assert result.amount_after_deductible == Decimal("80.00")
    assert result.estimated_reimbursement == Decimal("64.00")


def test_mixed_invoice_excludes_cosmetic_grooming() -> None:
    store = SampleStore()
    invoice = store.get_invoice("INV-MAPLE-MIXED-002", OWNER)
    policy = store.get_policy("POL-MAPLE-GOLD", OWNER)
    result = calculate_estimated_reimbursement(invoice, policy)

    decisions = {item.line_id: item.decision for item in result.line_assessments}
    assert decisions["L3"] == LineDecision.POTENTIALLY_EXCLUDED
    assert result.potentially_eligible_total == Decimal("500.00")
    assert result.potentially_excluded_total == Decimal("65.00")
    # remaining deductible 200; (500-200)*0.80 = 240.00
    assert result.estimated_reimbursement == Decimal("240.00")


def test_dental_is_excluded_on_basic_plan() -> None:
    store = SampleStore()
    invoice = store.get_invoice("INV-PIXEL-DENTAL-001", OWNER)
    policy = store.get_policy("POL-PIXEL-BASIC", OWNER)
    result = calculate_estimated_reimbursement(invoice, policy)

    assert result.status == ReimbursementStatus.NOT_ELIGIBLE
    assert result.estimated_reimbursement == Decimal("0.00")
    assert result.line_assessments[0].decision == LineDecision.POTENTIALLY_EXCLUDED


def test_waiting_period_blocks_early_illness_claim() -> None:
    store = SampleStore()
    invoice = store.get_invoice("INV-PIXEL-WAIT-002", OWNER)
    policy = store.get_policy("POL-PIXEL-BASIC", OWNER)
    result = calculate_estimated_reimbursement(invoice, policy)

    assert result.status == ReimbursementStatus.NOT_ELIGIBLE
    assert all(item.decision == LineDecision.POTENTIALLY_EXCLUDED for item in result.line_assessments)


def test_missing_reimbursement_percentage_is_indeterminate() -> None:
    store = SampleStore()
    invoice = store.get_invoice("INV-MAPLE-WELLNESS-001", OWNER)
    policy = store.get_policy("POL-MAPLE-GOLD", OWNER)
    incomplete = policy.model_copy(update={"reimbursement_percentage": None})
    result = calculate_estimated_reimbursement(invoice, incomplete)

    assert result.status == ReimbursementStatus.INDETERMINATE
    assert result.estimated_reimbursement is None
    assert any(flag.field == "reimbursement_percentage" for flag in result.uncertainty_flags)


def test_annual_limit_caps_reimbursement() -> None:
    store = SampleStore()
    invoice = store.get_invoice("INV-MAPLE-MIXED-002", OWNER)
    policy = store.get_policy("POL-MAPLE-GOLD", OWNER)
    capped = policy.model_copy(update={"coverage_used": Decimal("9990.00")})
    result = calculate_estimated_reimbursement(invoice, capped)

    assert result.remaining_annual_limit_before == Decimal("10.00")
    assert result.estimated_reimbursement == Decimal("10.00")


def test_uses_decimal_not_float() -> None:
    store = SampleStore()
    invoice = store.get_invoice("INV-MAPLE-WELLNESS-001", OWNER)
    policy = store.get_policy("POL-MAPLE-GOLD", OWNER)
    result = calculate_estimated_reimbursement(invoice, policy)
    assert isinstance(result.estimated_reimbursement, Decimal)
