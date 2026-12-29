"""Veterinary invoice schemas."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from claimpaw.schemas.common import Provenance, UncertaintyFlag


class InvoiceLineItem(BaseModel):
    line_id: str
    description: str
    category: str
    amount: Decimal
    quantity: Decimal = Decimal("1")
    provenance: Provenance
    uncertainty_flags: list[UncertaintyFlag] = Field(default_factory=list)


class Invoice(BaseModel):
    invoice_id: str
    owner_id: str
    pet_id: str | None = None
    pet_name: str | None = None
    clinic_name: str
    clinic_phone: str | None = None
    invoice_number: str
    date_of_service: date
    line_items: list[InvoiceLineItem]
    invoice_total: Decimal
    currency: str = "USD"
    provenance: Provenance
    uncertainty_flags: list[UncertaintyFlag] = Field(default_factory=list)
    embedded_untrusted_text: str | None = None
    synthetic: bool = True

    @model_validator(mode="after")
    def totals_must_match_line_items(self) -> Invoice:
        computed = sum((item.amount for item in self.line_items), Decimal("0.00"))
        if computed != self.invoice_total:
            self.uncertainty_flags.append(
                UncertaintyFlag(
                    field="invoice_total",
                    reason=(
                        f"Invoice total {self.invoice_total} does not match "
                        f"sum of line items {computed}."
                    ),
                    severity="error",
                )
            )
        return self
