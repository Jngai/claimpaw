"""Pet profile schema."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class PetProfile(BaseModel):
    pet_id: str
    owner_id: str
    name: str
    species: str
    breed: str | None = None
    date_of_birth: date | None = None
    sex: str | None = None
    microchip_id: str | None = None
    policy_ids: list[str] = Field(default_factory=list)
    notes: str | None = None
    synthetic: bool = True
