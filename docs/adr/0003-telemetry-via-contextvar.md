# ADR 0003: Request-scoped telemetry via ContextVar and middleware

**Status:** accepted

**Context.** We want per-call LLM metrics and gate results without changing the signatures of domain engines.

**Decision.** A `ContextVar` holds a `RequestTelemetry` object for the duration of a request. `GroqService.complete_json` and the gate append metrics to it; an HTTP middleware persists them after the response is produced, for 2xx as well as 4xx/5xx. Engines only pass a `purpose` label. Persistence is best effort.

**Consequences.** Engines stay clean and tests use the real `GroqService` with a scripted fake SDK client. A telemetry failure never breaks a user response, at the cost of possible loss on a crash. A case is identified by the `X-Case-Id` header so phases can be joined without storing user identity.
