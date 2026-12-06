"""Async wrapper around the Groq SDK: strict JSON output, bounded retries, call telemetry."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from functools import lru_cache
from typing import Any, TypeVar

import groq
from groq import AsyncGroq
from pydantic import BaseModel, ValidationError

from app import telemetry
from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class GroqServiceError(Exception):
    """Any failure talking to / interpreting the LLM. Maps to an HTTP status.

    `outcome` is the analytics classification (see telemetry.OUTCOMES).
    """

    def __init__(self, status_code: int, detail: str, outcome: str = "provider_error"):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.outcome = outcome


class GroqService:
    def __init__(self, settings: Settings | None = None, client: AsyncGroq | None = None):
        self._settings = settings or get_settings()
        self._client = client

    def _get_client(self) -> AsyncGroq:
        if self._client is None:
            if not self._settings.groq_api_key:
                raise GroqServiceError(
                    503, "GROQ_API_KEY is not configured on the server.", "not_configured"
                )
            # SDK-level retries disabled: we run our own bounded retry loop.
            self._client = AsyncGroq(
                api_key=self._settings.groq_api_key,
                timeout=self._settings.groq_timeout_seconds,
                max_retries=0,
            )
        return self._client

    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None = None,
        purpose: str = "unspecified",
    ) -> dict[str, Any]:
        """Run a chat completion that is guaranteed to be a JSON object (or raise).

        Every logical call (after retries) emits one telemetry record.
        """
        metric = telemetry.LLMCallMetric(purpose=purpose, model=self._settings.groq_model)
        t0 = time.perf_counter()
        try:
            data = await self._complete(system_prompt, user_prompt, temperature, metric)
            metric.outcome = "success"
            metric.http_status = 200
            return data
        except GroqServiceError as exc:
            metric.outcome = exc.outcome
            metric.http_status = exc.status_code
            raise
        finally:
            metric.latency_ms = int((time.perf_counter() - t0) * 1000)
            telemetry.record_call(metric)

    async def _complete(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None,
        metric: telemetry.LLMCallMetric,
    ) -> dict[str, Any]:
        client = self._get_client()
        temp = self._settings.groq_temperature if temperature is None else temperature
        attempts = self._settings.groq_max_retries + 1

        for attempt in range(attempts):
            metric.attempts = attempt + 1
            last = attempt == attempts - 1
            try:
                resp = await client.chat.completions.create(
                    model=self._settings.groq_model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=temp,
                    response_format={"type": "json_object"},
                )
                usage = getattr(resp, "usage", None)
                metric.prompt_tokens = getattr(usage, "prompt_tokens", None)
                metric.completion_tokens = getattr(usage, "completion_tokens", None)
                metric.total_tokens = getattr(usage, "total_tokens", None)
                content = resp.choices[0].message.content or ""
                try:
                    data = json.loads(content)
                except json.JSONDecodeError as exc:
                    raise GroqServiceError(502, "LLM returned invalid JSON.", "invalid_json") from exc
                if not isinstance(data, dict):
                    raise GroqServiceError(
                        502, "LLM returned JSON that is not an object.", "invalid_json"
                    )
                return data
            except groq.RateLimitError as exc:
                logger.warning("Groq rate limit (attempt %d/%d)", attempt + 1, attempts)
                if last:
                    raise GroqServiceError(
                        429, "LLM provider rate limit reached. Retry shortly.", "rate_limited"
                    ) from exc
            except groq.APIConnectionError as exc:  # includes timeouts
                logger.warning(
                    "Groq connection error (attempt %d/%d): %s", attempt + 1, attempts, exc
                )
                if last:
                    raise GroqServiceError(
                        503, "Could not reach the LLM provider.", "connection_error"
                    ) from exc
            except groq.APIStatusError as exc:
                if exc.status_code >= 500 and not last:
                    logger.warning(
                        "Groq %s (attempt %d/%d)", exc.status_code, attempt + 1, attempts
                    )
                else:
                    raise GroqServiceError(
                        502, f"LLM provider error (HTTP {exc.status_code}).", "provider_error"
                    ) from exc
            await asyncio.sleep(min(2**attempt, 8))

        raise GroqServiceError(502, "LLM call failed.", "provider_error")  # pragma: no cover


def parse_llm_output(model: type[T], data: dict[str, Any]) -> T:
    """Validate raw LLM JSON against a Pydantic model; failures become HTTP 502."""
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        logger.error("LLM output failed schema validation: %s", exc)
        telemetry.mark_last_call("schema_violation")
        raise GroqServiceError(
            502, "LLM output did not match the expected schema; please retry.", "schema_violation"
        ) from exc


@lru_cache
def get_groq_service() -> GroqService:
    """FastAPI dependency (overridable in tests)."""
    return GroqService()
