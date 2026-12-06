from fastapi import APIRouter, Depends

from app.db import record_phase
from app.engine.poka_yoke import run_poka_yoke
from app.engine.yokoten import run_yokoten
from app.schemas.poka_yoke import PokaYokeRequest, PokaYokeResponse
from app.schemas.yokoten import YokotenRequest, YokotenResponse
from app.services.groq_service import GroqService, get_groq_service

router = APIRouter(tags=["D5/D6 - Poka-Yoke", "D7/D8 - Yokoten"])


@router.post(
    "/poka-yoke/design",
    response_model=PokaYokeResponse,
    summary="Design error-proofing safeguards (D5) and stress-test them (D6)",
)
async def design_poka_yoke(
    req: PokaYokeRequest, service: GroqService = Depends(get_groq_service)
) -> PokaYokeResponse:
    result = await run_poka_yoke(req, service)
    await record_phase("D5_D6_POKA_YOKE", req.model_dump(), result.model_dump())
    return result


@router.post(
    "/yokoten/closure",
    response_model=YokotenResponse,
    summary="Cognitive closure: concept map + horizontal deployment (D7/D8)",
)
async def yokoten_closure(
    req: YokotenRequest, service: GroqService = Depends(get_groq_service)
) -> YokotenResponse:
    result = await run_yokoten(req, service)
    await record_phase("D7_D8_YOKOTEN", req.model_dump(), result.model_dump())
    return result
