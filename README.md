# CDA Analytics Platform

**Cognitive Decision Architecture (CDA)** is a B2B crisis-management API that walks operators through an 8D flow
(containment → diagnosis → error-proof solution → institutional learning) with an LLM, guarded by deterministic
Python validation. This repository contains the operational backend **and** an analytics engineering layer that
measures how the system behaves in production: LLM reliability, model migrations, gate friction and case funnel.

```
 Operators ─► FastAPI (CDA)  ──► Groq LLM
                 │  request-scoped telemetry (no payloads)
                 ▼
          SQLite/PostgreSQL ──► extract_load.py ──► DuckDB raw ──► dbt (staging → intermediate → marts)
          (operational)          incremental,            │                      │
                                 idempotent              │                      ├─► data tests, contracts, unit tests
                                                         └─ source_system       └─► dashboard (static HTML)
```

## What is in here

| Path | Purpose |
|---|---|
| `app/` | FastAPI service: 4 domain engines, Poka-Yoke gate, Groq client, telemetry middleware, test console (`/app`) |
| `pipelines/` | Synthetic data generator, incremental loader (SQLite → DuckDB), dashboard builder |
| `analytics/` | dbt project: seeds, sources, staging/intermediate/marts, contracts, tests, unit tests, exposures |
| `tests/` | 23 pytest tests: gating, containment, telemetry, pipelines |
| `docs/` | Architecture, data model, metrics catalog, runbook, ADRs, project history |
| `reports/dashboard.html` | Generated dashboard (self-contained, no external requests) |

## Quick start

```bash
make install            # venv + dependencies
make all                # lint, test, synthetic data, load, dbt build (models + tests), dashboard
```

Run the API (needs a Groq key in `.env`, see `.env.example`):

```bash
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Then open `http://localhost:8765/` (test console) or `/docs` (Swagger).

## Design principles

- **Poka-Yoke first.** Incomplete IS / IS NOT matrices are rejected with HTTP 422 *before* any LLM call; LLM output is re-validated after.
- **Privacy by design.** Telemetry tables hold metrics only. The table with incident text (`phase_records`) is never loaded into the warehouse.
- **Contracts at the boundary.** Marts enforce column contracts; domain invariants (for example "the gate is never bypassed") are tested as singular dbt tests.
- **Reproducible.** Synthetic data is deterministic (seed 42); the loader is idempotent; CI rebuilds everything from scratch.
- **Honest data.** Rows carry `source_system`; the dashboard shows a banner whenever synthetic data is present.

## Caveats

- The warehouse in this repo is filled with **synthetic data** that encodes realistic behaviours (adoption growth, spike days, a model migration, gate friction declining over time). It illustrates the pipeline; it is not production evidence.
- Model prices in `analytics/seeds/seed_model_pricing.csv` are **illustrative placeholders**. Verify against provider pricing before using cost figures.
- The dashboard palette follows the documented reference palette; the automated colour validator could not be run in the build environment.
- No authentication or multi-tenancy yet (see `docs/architecture.md`, "Known gaps").

See [`docs/`](docs/) for details.
