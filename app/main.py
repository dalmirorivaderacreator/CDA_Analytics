"""FastAPI entrypoint: `uvicorn app.main:app --reload` -> Swagger UI at /docs."""
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app import telemetry
from app.api.v1.router import api_router
from app.config import get_settings
from app.db import dispose_db, init_db, persist_request
from app.services.groq_service import GroqServiceError

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    yield
    await dispose_db()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Autonomous crisis management & systemic diagnosis (8D, Systems Thinking, Poka-Yoke).\n\n"
        "Flow: **D3** containment -> **D2/D4** IS/IS NOT diagnosis -> **D5/D6** Poka-Yoke + "
        "provocation test -> **D7/D8** Yokoten.\n\n"
        "Send `X-Case-Id` (UUID) to group the phases of one incident; the API echoes it back."
    ),
    lifespan=lifespan,
)


@app.middleware("http")
async def telemetry_middleware(request: Request, call_next):
    """Capture one telemetry record per instrumented POST (also for 4xx/5xx responses)."""
    phase = telemetry.PHASE_BY_PATH.get(request.url.path)
    if phase is None or request.method != "POST":
        return await call_next(request)

    channel = "ui" if request.headers.get("x-client", "").lower() == "ui" else "api"
    t = telemetry.RequestTelemetry(
        case_id=telemetry.normalize_case_id(request.headers.get("x-case-id")),
        phase=phase,
        channel=channel,
    )
    token = telemetry.activate(t)
    started = time.perf_counter()
    try:
        response = await call_next(request)
        t.http_status = response.status_code
        response.headers["X-Case-Id"] = t.case_id
        return response
    finally:
        t.duration_ms = int((time.perf_counter() - started) * 1000)
        telemetry.deactivate(token)
        await persist_request(t)


# Added last => outermost, so CORS headers also cover telemetry-generated responses.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,  # required to be False with wildcard origins
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Case-Id"],
)


@app.exception_handler(GroqServiceError)
async def groq_error_handler(_: Request, exc: GroqServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/health", tags=["Meta"])
async def health() -> dict[str, str]:
    return {"status": "ok", "version": settings.app_version}


app.include_router(api_router, prefix="/api/v1")

# Built-in test console (static single page) -> http://localhost:<port>/app/
app.mount("/app", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="ui")


@app.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    return RedirectResponse("/app/")
