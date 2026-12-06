from fastapi import APIRouter, Depends, HTTPException

from app import telemetry
from app.db import record_phase
from app.engine.diagnosis import MatrixIncompleteError, run_diagnosis, validate_matrix_completeness
from app.schemas.matrix import DiagnosisResponse, MatrixIsIsNotInput
from app.services.groq_service import GroqService, get_groq_service

router = APIRouter(prefix="/diagnosis", tags=["D2/D4 - IS / IS NOT & Root Cause"])


@router.post(
    "/analyze",
    response_model=DiagnosisResponse,
    summary="Validate the IS / IS NOT matrix, then run 3-legged root cause analysis",
    responses={422: {"description": "Matrix incomplete: operator must supply the listed fields."}},
)
async def analyze(
    matrix: MatrixIsIsNotInput, service: GroqService = Depends(get_groq_service)
) -> DiagnosisResponse:
    """Poka-Yoke gate: all 4 dimensions need both IS and IS NOT, otherwise HTTP 422
    and the LLM is never called."""
    t = telemetry.current()
    try:
        validate_matrix_completeness(matrix)  # gate evaluation is recorded for analytics
    except MatrixIncompleteError as exc:
        if t:
            t.gate = telemetry.GateResult(passed=False, missing_fields=exc.missing_fields)
        raise HTTPException(
            status_code=422,
            detail={
                "error": "MATRIX_INCOMPLETE",
                "message": str(exc),
                "missing_fields": exc.missing_fields,
                "action_required": "Operator must provide the missing IS / IS NOT entries.",
            },
        ) from exc
    if t:
        t.gate = telemetry.GateResult(passed=True, missing_fields=[])

    result = await run_diagnosis(matrix, service)  # re-validates (defense in depth)
    await record_phase("D2_D4_DIAGNOSIS", matrix.model_dump(), result.model_dump())
    return result
