"""Schemas for Module 1 - Emergency & Containment (D3)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class IncidentInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    description: str = Field(
        min_length=10,
        max_length=8000,
        description="Raw incident description as reported by the operator.",
    )


class ContainmentAction(BaseModel):
    action_id: int = Field(ge=1, le=3)
    title: str = Field(min_length=1)
    execution_steps: str = Field(min_length=1)


class ContainmentPlan(BaseModel):
    phase: Literal["D3_CONTAINMENT"] = "D3_CONTAINMENT"
    target_stabilization_time_minutes: int = 15
    provisional_actions: list[ContainmentAction] = Field(min_length=3, max_length=3)

    @field_validator("provisional_actions")
    @classmethod
    def _ids_are_1_2_3(cls, v: list[ContainmentAction]) -> list[ContainmentAction]:
        if [a.action_id for a in v] != [1, 2, 3]:
            raise ValueError("action_id values must be exactly 1, 2, 3 in order")
        return v
