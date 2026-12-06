from fastapi import APIRouter

from app.api.v1 import endpoints_crisis, endpoints_diagnosis, endpoints_poka_yoke

api_router = APIRouter()
api_router.include_router(endpoints_crisis.router)
api_router.include_router(endpoints_diagnosis.router)
api_router.include_router(endpoints_poka_yoke.router)
