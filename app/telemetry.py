"""Request-scoped telemetry for analytics.

Design notes (see docs/adr/0003-telemetry-via-contextvar.md):
- A mutable `RequestTelemetry` object is created by the HTTP middleware and stored in a
  ContextVar, so the LLM service and endpoints can report metrics without changing the
  signatures of the domain engines.
- Only *operational* facts are captured (ids, timings, token counts, outcomes). Incident
  text and LLM payloads never enter the analytics path (privacy by design).
"""
from __future__ import annotations

import uuid
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from datetime import UTC, datetime

# POST path -> phase label (the only routes that are instrumented).
PHASE_BY_PATH: dict[str, str] = {
    "/api/v1/crisis/containment": "D3_CONTAINMENT",
    "/api/v1/diagnosis/analyze": "D2_D4_DIAGNOSIS",
    "/api/v1/poka-yoke/design": "D5_D6_POKA_YOKE",
    "/api/v1/yokoten/closure": "D7_D8_YOKOTEN",
}

# Closed vocabulary for llm_calls.outcome (mirrored by dbt accepted_values tests).
OUTCOMES = (
    "success",
    "rate_limited",
    "connection_error",
    "provider_error",
    "invalid_json",
    "schema_violation",
    "semantic_violation",
    "not_configured",
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class LLMCallMetric:
    purpose: str
    model: str
    started_at: datetime = field(default_factory=_utcnow)
    latency_ms: int = 0
    attempts: int = 0
    outcome: str = "unknown"
    http_status: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


@dataclass
class GateResult:
    passed: bool
    missing_fields: list[str]


@dataclass
class RequestTelemetry:
    case_id: str
    phase: str
    channel: str = "api"
    http_status: int = 500
    duration_ms: int = 0
    calls: list[LLMCallMetric] = field(default_factory=list)
    gate: GateResult | None = None


_current: ContextVar[RequestTelemetry | None] = ContextVar("cda_request_telemetry", default=None)


def normalize_case_id(raw: str | None) -> str:
    """Accept a client-supplied UUID so phases of one incident share a case_id."""
    if raw:
        try:
            return str(uuid.UUID(raw))
        except ValueError:
            pass
    return str(uuid.uuid4())


def activate(t: RequestTelemetry) -> Token:
    return _current.set(t)


def deactivate(token: Token) -> None:
    _current.reset(token)


def current() -> RequestTelemetry | None:
    return _current.get()


def record_call(metric: LLMCallMetric) -> None:
    t = _current.get()
    if t is not None:
        t.calls.append(metric)


def mark_last_call(outcome: str) -> None:
    """Re-classify the most recent call (e.g. HTTP 200 but the payload failed validation)."""
    t = _current.get()
    if t is not None and t.calls:
        t.calls[-1].outcome = outcome
