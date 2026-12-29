"""Deterministic reimbursement estimates. The LLM never performs this math."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from claimpaw.schemas.invoice import Invoice, InvoiceLineItem
from claimpaw.schemas.policy import CalculationOrder, InsurancePolicy
from claimpaw.schemas.reimbursement import (
    LineDecision,
    LineItemAssessment,
    ReimbursementResult,
    ReimbursementStatus,
)
from claimpaw.schemas.common import UncertaintyFlag
from claimpaw.services.money import ZERO, money


def _normalize(text: str) -> str:
    return text.lower()


def _matches_keywords(item: InvoiceLineItem, keywords: list[str]) -> bool:
    haystack = f"{item.description} {item.category}".lower()
    return any(keyword.lower() in haystack for keyword in keywords)


def assess_line_item(item: InvoiceLineItem, policy: InsurancePolicy, invoice: Invoice) -> LineItemAssessment:
    citations = []

    if invoice.date_of_service < policy.effective_date or invoice.date_of_service > policy.expiration_date:
        return LineItemAssessment(
            line_id=item.line_id,
            description=item.description,
            amount=money(item.amount),
            decision=LineDecision.POTENTIALLY_EXCLUDED,
            reason="Date of service is outside the documented policy effective period.",
            citations=[],
        )

    invoice_categories = {line.category.lower() for line in invoice.line_items}
    for waiting in policy.waiting_periods:
        eligible_on = policy.effective_date + timedelta(days=waiting.days)
        if invoice.date_of_service >= eligible_on:
            continue
        applies_to_line = item.category.lower() == waiting.category.lower()
        illness_visit_exam = (
            waiting.category.lower() == "illness"
            and item.category.lower() == "exam"
            and "illness" in invoice_categories
        )
        if applies_to_line or illness_visit_exam:
            return LineItemAssessment(
                line_id=item.line_id,
                description=item.description,
                amount=money(item.amount),
                decision=LineDecision.POTENTIALLY_EXCLUDED,
                reason=(
                    f"Date of service falls within the documented {waiting.days}-day "
                    f"waiting period for {waiting.category}."
                ),
                citations=[waiting.citation],
            )

    for exclusion in policy.exclusions:
        if item.category.lower() == exclusion.category.lower() or _matches_keywords(item, exclusion.keywords):
            return LineItemAssessment(
                line_id=item.line_id,
                description=item.description,
                amount=money(item.amount),
                decision=LineDecision.POTENTIALLY_EXCLUDED,
                reason=exclusion.description,
                citations=[exclusion.citation],
            )

    matching_rules = [
        rule for rule in policy.coverage_rules if rule.category.lower() == item.category.lower()
    ]
    if matching_rules:
        rule = matching_rules[0]
        if not rule.covered:
            return LineItemAssessment(
                line_id=item.line_id,
                description=item.description,
                amount=money(item.amount),
                decision=LineDecision.POTENTIALLY_EXCLUDED,
                reason=rule.description,
                citations=[rule.citation],
            )
        return LineItemAssessment(
            line_id=item.line_id,
            description=item.description,
            amount=money(item.amount),
            decision=LineDecision.POTENTIALLY_ELIGIBLE,
            reason=rule.description,
            citations=[rule.citation],
        )

    return LineItemAssessment(
        line_id=item.line_id,
        description=item.description,
        amount=money(item.amount),
        decision=LineDecision.INDETERMINATE,
        reason="No documented coverage rule or exclusion matched this line item.",
        citations=[],
    )


def calculate_estimated_reimbursement(
    invoice: Invoice,
    policy: InsurancePolicy,
) -> ReimbursementResult:
    flags: list[UncertaintyFlag] = list(invoice.uncertainty_flags) + list(policy.uncertainty_flags)
    assessments = [assess_line_item(item, policy, invoice) for item in invoice.line_items]

    eligible_total = money(
        sum((item.amount for item in assessments if item.decision == LineDecision.POTENTIALLY_ELIGIBLE), ZERO())
    )
    excluded_total = money(
        sum((item.amount for item in assessments if item.decision == LineDecision.POTENTIALLY_EXCLUDED), ZERO())
    )
    indeterminate_items = [item for item in assessments if item.decision == LineDecision.INDETERMINATE]

    missing_financials = []
    if policy.annual_deductible is None:
        missing_financials.append("annual_deductible")
    if policy.reimbursement_percentage is None:
        missing_financials.append("reimbursement_percentage")
    if policy.annual_coverage_limit is None:
        missing_financials.append("annual_coverage_limit")

    if invoice.pet_id and invoice.pet_id != policy.pet_id:
        flags.append(
            UncertaintyFlag(
                field="pet_id",
                reason="Invoice pet does not match the policy pet.",
                severity="error",
            )
        )
        return ReimbursementResult(
            status=ReimbursementStatus.INDETERMINATE,
            invoice_id=invoice.invoice_id,
            policy_id=policy.policy_id,
            invoice_total=money(invoice.invoice_total),
            potentially_eligible_total=eligible_total,
            potentially_excluded_total=excluded_total,
            line_assessments=assessments,
            uncertainty_flags=flags,
        )

    if missing_financials or indeterminate_items or any(flag.severity == "error" for flag in flags):
        for field in missing_financials:
            flags.append(
                UncertaintyFlag(
                    field=field,
                    reason="Required policy value is missing, so reimbursement cannot be calculated.",
                    severity="error",
                )
            )
        if indeterminate_items:
            flags.append(
                UncertaintyFlag(
                    field="line_items",
                    reason="One or more invoice lines could not be classified from documented policy terms.",
                    severity="error",
                )
            )
        return ReimbursementResult(
            status=ReimbursementStatus.INDETERMINATE,
            invoice_id=invoice.invoice_id,
            policy_id=policy.policy_id,
            invoice_total=money(invoice.invoice_total),
            potentially_eligible_total=eligible_total,
            potentially_excluded_total=excluded_total,
            line_assessments=assessments,
            uncertainty_flags=flags,
        )

    remaining_deductible = money(max(policy.annual_deductible - policy.deductible_used, ZERO()))
    remaining_limit = money(max(policy.annual_coverage_limit - policy.coverage_used, ZERO()))
    percentage = policy.reimbursement_percentage
    assert policy.annual_deductible is not None
    assert percentage is not None
    assert policy.annual_coverage_limit is not None

    if eligible_total == ZERO():
        return ReimbursementResult(
            status=ReimbursementStatus.NOT_ELIGIBLE,
            invoice_id=invoice.invoice_id,
            policy_id=policy.policy_id,
            invoice_total=money(invoice.invoice_total),
            potentially_eligible_total=eligible_total,
            potentially_excluded_total=excluded_total,
            remaining_deductible_before=remaining_deductible,
            deductible_applied=ZERO(),
            amount_after_deductible=ZERO(),
            reimbursement_percentage=percentage,
            amount_after_coinsurance=ZERO(),
            remaining_annual_limit_before=remaining_limit,
            annual_limit_applied=ZERO(),
            estimated_reimbursement=ZERO(),
            calculation_order=policy.calculation_order.value,
            line_assessments=assessments,
            uncertainty_flags=flags,
        )

    if policy.calculation_order == CalculationOrder.DEDUCTIBLE_THEN_COINSURANCE:
        deductible_applied = money(min(eligible_total, remaining_deductible))
        after_deductible = money(eligible_total - deductible_applied)
        after_coinsurance = money(after_deductible * percentage)
    else:
        after_coinsurance_before_deductible = money(eligible_total * percentage)
        deductible_applied = money(min(after_coinsurance_before_deductible, remaining_deductible))
        after_deductible = after_coinsurance_before_deductible
        after_coinsurance = money(after_coinsurance_before_deductible - deductible_applied)

    limit_applied = money(min(after_coinsurance, remaining_limit))
    estimated = limit_applied

    return ReimbursementResult(
        status=ReimbursementStatus.ESTIMATED,
        invoice_id=invoice.invoice_id,
        policy_id=policy.policy_id,
        invoice_total=money(invoice.invoice_total),
        potentially_eligible_total=eligible_total,
        potentially_excluded_total=excluded_total,
        remaining_deductible_before=remaining_deductible,
        deductible_applied=deductible_applied,
        amount_after_deductible=after_deductible,
        reimbursement_percentage=percentage,
        amount_after_coinsurance=after_coinsurance,
        remaining_annual_limit_before=remaining_limit,
        annual_limit_applied=money(after_coinsurance - limit_applied),
        estimated_reimbursement=estimated,
        calculation_order=policy.calculation_order.value,
        line_assessments=assessments,
        uncertainty_flags=flags,
    )
