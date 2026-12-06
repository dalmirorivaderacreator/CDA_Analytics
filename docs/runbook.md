# Runbook

## Setup

```bash
make install
cp .env.example .env     # set GROQ_API_KEY; the file is gitignored
```

## Full pipeline

```bash
make all                 # lint → test → synth → load → dbt-build → report
```

Individual steps: `make synth`, `make load`, `make dbt-build`, `make dbt-docs`, `make report`.

## Loading real telemetry

```bash
.venv/bin/python -m pipelines.extract_load --source cda.db --source-name app --warehouse warehouse/cda.duckdb
```

Re-running inserts nothing new unless the source has new rows. Use `--full-refresh` to reload a source from scratch.

## Operating the API

```bash
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Bind to `127.0.0.1` unless the key-backed API is protected: it consumes the Groq quota of the configured key.

## Troubleshooting

| Symptom | Cause / action |
|---|---|
| 404 from Groq | Model not available to the account; set `GROQ_MODEL` |
| 429 on consecutive phases | Free-tier rate limit; the UI retries, API clients must too |
| dbt "contract" error | A mart column or type changed; update `_marts.yml` deliberately |
| Source freshness error | `app` data is stale; run the loader |
| Dashboard shows synthetic banner | Warehouse contains `source_system = 'synthetic'` rows |
