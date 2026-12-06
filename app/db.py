"""Async SQLAlchemy persistence: operational source tables for the analytics platform.

Tables (the *raw* contract consumed by `pipelines/extract_load.py` and dbt sources):
- cases          one row per incident case (groups the phases an operator runs)
- api_requests   one row per instrumented API request (incl. failures such as 422/429/502)
- llm_calls      one row per logical LLM call (after retries): latency, tokens, outcome
- gate_checks    one row per IS / IS NOT gate evaluation
- phase_records  audit trail with request/response payloads (NEVER loaded to the warehouse)
"""
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app import telemetry
from app.config import get_settings

logger = logging.getLogger(__name__)

engine = create_async_engine(get_settings().db_url)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Case(Base):
    __tablename__ = "cases"

    case_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    channel: Mapped[str] = mapped_column(String(16), default="api")  # ui | api


class ApiRequest(Base):
    __tablename__ = "api_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.case_id"), index=True)
    phase: Mapped[str] = mapped_column(String(32), index=True)
    http_status: Mapped[int] = mapped_column(Integer)
    duration_ms: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class LlmCall(Base):
    __tablename__ = "llm_calls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.case_id"), index=True)
    phase: Mapped[str] = mapped_column(String(32), index=True)
    purpose: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(64))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    latency_ms: Mapped[int] = mapped_column(Integer)
    attempts: Mapped[int] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(24), index=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)


class GateCheck(Base):
    __tablename__ = "gate_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.case_id"), index=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    passed: Mapped[bool] = mapped_column(Boolean)
    n_missing: Mapped[int] = mapped_column(Integer)
    missing_fields: Mapped[list[str]] = mapped_column(JSON)


class PhaseRecord(Base):
    __tablename__ = "phase_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    phase: Mapped[str] = mapped_column(String(32), index=True)
    request: Mapped[dict[str, Any]] = mapped_column(JSON)
    response: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def dispose_db() -> None:
    await engine.dispose()


async def record_phase(phase: str, request: dict[str, Any], response: dict[str, Any]) -> None:
    """Best-effort audit write: a persistence failure must never break a crisis response."""
    t = telemetry.current()
    try:
        async with SessionLocal() as session:
            session.add(
                PhaseRecord(
                    case_id=t.case_id if t else None, phase=phase, request=request, response=response
                )
            )
            await session.commit()
    except Exception:  # noqa: BLE001
        logger.exception("Failed to persist phase record for %s", phase)


async def persist_request(t: telemetry.RequestTelemetry) -> None:
    """Best-effort write of one request's telemetry (case, request, LLM calls, gate check)."""
    try:
        async with SessionLocal() as session:
            if await session.get(Case, t.case_id) is None:
                session.add(Case(case_id=t.case_id, channel=t.channel))
                try:
                    await session.flush()
                except IntegrityError:  # concurrent request created the case first
                    await session.rollback()
            session.add(
                ApiRequest(
                    case_id=t.case_id, phase=t.phase, http_status=t.http_status, duration_ms=t.duration_ms
                )
            )
            for c in t.calls:
                session.add(
                    LlmCall(
                        case_id=t.case_id,
                        phase=t.phase,
                        purpose=c.purpose,
                        model=c.model,
                        started_at=c.started_at,
                        latency_ms=c.latency_ms,
                        attempts=c.attempts,
                        outcome=c.outcome,
                        http_status=c.http_status,
                        prompt_tokens=c.prompt_tokens,
                        completion_tokens=c.completion_tokens,
                        total_tokens=c.total_tokens,
                    )
                )
            if t.gate is not None:
                session.add(
                    GateCheck(
                        case_id=t.case_id,
                        passed=t.gate.passed,
                        n_missing=len(t.gate.missing_fields),
                        missing_fields=t.gate.missing_fields,
                    )
                )
            await session.commit()
    except Exception:  # noqa: BLE001
        logger.exception("Failed to persist telemetry for case %s", t.case_id)
