# Architecture

## Layers

1. **Operational service (`app/`)** — FastAPI, Pydantic v2, SQLAlchemy 2.0 async. Four engines map to the 8D phases:
   D3 containment, D2/D4 diagnosis (IS / IS NOT matrix → three-leg root cause), D5/D6 Poka-Yoke + provocation test,
   D7/D8 Yokoten closure (concept map + horizontal deployment).
2. **Telemetry (`app/telemetry.py`, `app/db.py`)** — a request-scoped `ContextVar` collects LLM call metrics and gate
   results; an HTTP middleware persists one record set per instrumented POST, including 4xx/5xx. See ADR 0003.
3. **Ingestion (`pipelines/extract_load.py`)** — incremental, idempotent copy of telemetry tables to DuckDB `raw`.
4. **Transformation (`analytics/`)** — dbt Core + dbt-duckdb: staging (views) → intermediate (views) → marts (tables, contracts enforced).
5. **Serving (`pipelines/report.py`)** — static dashboard that reads only the mart layer.

## Request lifecycle

1. Middleware opens a telemetry context and reads `X-Case-Id` (UUID, generated if absent) and `X-Client` (channel).
2. The endpoint validates input. For diagnosis, `validate_matrix_completeness` runs first; a failure is recorded as a
   gate check and returned as 422 `MATRIX_INCOMPLETE` with `missing_fields` — no LLM call is made.
3. `GroqService.complete_json` calls the model with strict JSON mode, retries with backoff, and records attempts,
   latency, token usage and an outcome (`success`, `rate_limited`, `connection_error`, `provider_error`,
   `invalid_json`, `schema_violation`, `semantic_violation`, `not_configured`).
4. The engine re-validates the output (schema and semantic checks such as unknown safeguard ids).
5. Middleware persists `cases`, `api_requests`, `llm_calls`, `gate_checks` (best effort: telemetry never breaks a response) and sets `X-Case-Id` on the response.

## Warehouse layers

| Layer | Materialization | Rule |
|---|---|---|
| `raw` | tables loaded by Python | primary key `(source_system, key)`; `raw._load_log` records every run |
| `staging` | views | one model per source, renaming/casting only, no joins |
| `intermediate` | views | business logic that is reused (pricing, funnel rollup, gate attempt ranking) |
| `marts` | tables | dimensions, facts, KPI marts; **contracts enforced**; `access: public` |

## Known gaps

- No authentication, authorization or tenant isolation; CORS is open (development only).
- Schema is created with `create_all` instead of migrations (Alembic is deferred, see ADR 0006).
- Telemetry persistence is best effort: a crashed process can drop the in-flight record set.
- No orchestration; `make all` / CI is the scheduler. In production use cron, Airflow or Dagster.
