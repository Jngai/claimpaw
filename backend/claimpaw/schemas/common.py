"""Shared schema types."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]


class Provenance(BaseModel):
    document_id: str
    document_type: str
    source_path: str
    page: int | None = None
    excerpt: str | None = None


class Citation(BaseModel):
    document_id: str
    section: str
    page: int | None = None
    quote: str
    source_path: str


class UncertaintyFlag(BaseModel):
    field: str
    reason: str
    severity: str = "warning"
