"""Schemas for Module 2 - IS / IS NOT matrix and 3-legged root cause (D2/D4)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MatrixIsIsNotInput(BaseModel):
    """Operator-supplied IS / IS NOT matrix across 4 dimensions.

    Fields default to "" on purpose: completeness is enforced by the
    Poka-Yoke gate (`validate_matrix_completeness`), which returns an
    explicit, field-level HTTP 422 instead of a generic schema error.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    incident_description: str = Field(
        default="", description="Context: short description of the incident."
    )

    # WHAT
    is_what: str = Field(default="", description="WHAT is affected.")
    is_not_what: str = Field(default="", description="WHAT could be affected but is NOT.")
    # WHERE
    is_where: str = Field(default="", description="WHERE (location/system) it is present.")
    is_not_where: str = Field(default="", description="WHERE (location/system) it is clean.")
    # WHEN
    is_when: str = Field(default="", description="WHEN (time/shift/phase) it is present.")
    is_not_when: str = Field(default="", description="WHEN (time/shift/phase) it is stable.")
    # HOW MUCH
    is_how_much: str = Field(default="", description="HOW MUCH: quantified scope.")
    is_not_how_much: str = Field(default="", description="HOW MUCH: impact not reached.")


class RootCauseLeg(BaseModel):
    statement: str = Field(min_length=1)
    supporting_evidence: list[str] = Field(
        default_factory=list,
        description="Facts taken from the IS / IS NOT matrix supporting the statement.",
    )


class RootCause3Legged(BaseModel):
    technical_occurrence: RootCauseLeg
    detection_escape: RootCauseLeg
    management_system_failure: RootCauseLeg


class DiagnosisResponse(BaseModel):
    phase: Literal["D2_D4_DIAGNOSIS"] = "D2_D4_DIAGNOSIS"
    matrix: MatrixIsIsNotInput
    root_cause: RootCause3Legged
