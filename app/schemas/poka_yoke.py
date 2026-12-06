"""Schemas for Module 3 - Poka-Yoke design and provocation test (D5/D6)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.matrix import RootCause3Legged

Leg = Literal["technical_occurrence", "detection_escape", "management_system_failure"]


class PokaYokeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    incident_description: str = Field(min_length=10, max_length=8000)
    root_cause: RootCause3Legged


class Safeguard(BaseModel):
    safeguard_id: int = Field(ge=1)
    type: Literal["physical", "logical", "procedural"]
    addresses_leg: Leg
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    why_failure_becomes_impossible: str = Field(min_length=1)


class PokaYokeDesign(BaseModel):
    safeguards: list[Safeguard] = Field(min_length=1, max_length=6)


class Loophole(BaseModel):
    safeguard_id: int
    loophole: str = Field(min_length=1)
    exploit_scenario: str = Field(min_length=1)
    severity: Literal["low", "medium", "high", "critical"]


class ProvocationStep(BaseModel):
    step_number: int = Field(ge=1)
    safeguard_id: int
    action: str = Field(min_length=1)
    expected_safe_outcome: str = Field(min_length=1)
    failure_indicator: str = Field(min_length=1)


class RabbitPartTest(BaseModel):
    objective: str = Field(min_length=1)
    safety_precautions: list[str] = Field(default_factory=list)
    steps: list[ProvocationStep] = Field(min_length=1)
    abort_criteria: str = Field(min_length=1)


class HackerAudit(BaseModel):
    loopholes: list[Loophole] = Field(min_length=1)
    rabbit_part_test: RabbitPartTest


class PokaYokeResponse(BaseModel):
    phase: Literal["D5_D6_POKA_YOKE"] = "D5_D6_POKA_YOKE"
    safeguards: list[Safeguard]
    hacker_audit: HackerAudit
