from fastapi import APIRouter, Depends

from app.db import record_phase
from app.engine.emergency import run_containment
from app.schemas.incident import ContainmentPlan, IncidentInput
from app.services.groq_service import GroqService, get_groq_service

router = APIRouter(prefix="/crisis", tags=["D3 - Emergency & Containment"])


@router.post(
    "/containment",
    response_model=ContainmentPlan,
    summary="Get 3 provisional containment actions (<15 min)",
)
async def containment(
    incident: IncidentInput, service: GroqService = Depends(get_groq_service)
) -> ContainmentPlan:
    """Operational tourniquet only. No root cause analysis happens in this phase."""
    plan = await run_containment(incident, service)
    await record_phase("D3_CONTAINMENT", incident.model_dump(), plan.model_dump())
    return plan
