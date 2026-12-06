"""Schemas for Module 4 - Cognitive closure & Yokoten (D7/D8)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.incident import ContainmentPlan
from app.schemas.matrix import MatrixIsIsNotInput, RootCause3Legged
from app.schemas.poka_yoke import PokaYokeResponse


class YokotenRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    incident_description: str = Field(min_length=10, max_length=8000)
    containment: ContainmentPlan | None = None
    matrix: MatrixIsIsNotInput | None = None
    root_cause: RootCause3Legged
    poka_yoke: PokaYokeResponse


class ConceptNode(BaseModel):
    id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    category: Literal[
        "incident", "symptom", "cause", "control_gap", "policy_gap", "safeguard", "lesson"
    ]


class ConceptEdge(BaseModel):
    source: str
    target: str
    relation: str = Field(min_length=1, description="e.g. 'causes', 'escaped because', 'prevented by'")


class YokotenDeployment(BaseModel):
    target_unit: str = Field(min_length=1, description="Plant / line / unit type to replicate to.")
    action: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    priority: Literal["low", "medium", "high"]


class ConceptMap(BaseModel):
    nodes: list[ConceptNode] = Field(min_length=2)
    edges: list[ConceptEdge] = Field(min_length=1)

    @model_validator(mode="after")
    def _edges_reference_known_nodes(self) -> "ConceptMap":
        ids = [n.id for n in self.nodes]
        if len(set(ids)) != len(ids):
            raise ValueError("concept map node ids must be unique")
        known = set(ids)
        for e in self.edges:
            if e.source not in known or e.target not in known:
                raise ValueError(f"edge {e.source}->{e.target} references an unknown node")
        return self


class YokotenResponse(BaseModel):
    phase: Literal["D7_D8_YOKOTEN"] = "D7_D8_YOKOTEN"
    concept_map: ConceptMap
    lessons_learned: list[str] = Field(min_length=1)
    horizontal_deployments: list[YokotenDeployment] = Field(min_length=1)
