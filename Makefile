.PHONY: install test lint fmt synth load dbt-build dbt-docs report all clean
PY := .venv/bin/python
DBT := cd analytics && ../.venv/bin/dbt
SOURCE ?= warehouse/synthetic_source.db

install:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt -r requirements-analytics.txt ruff

test:
	.venv/bin/pytest -q

lint:
	.venv/bin/ruff check app pipelines tests

fmt:
	.venv/bin/ruff check --fix app pipelines tests

synth:  ## deterministic synthetic operational data (seed 42)
	$(PY) -m pipelines.generate_synthetic --out $(SOURCE) --cases 3000 --days 180 --end-date 2026-11-30 --seed 42

load:  ## incremental, idempotent load into DuckDB raw schema
	$(PY) -m pipelines.extract_load --source $(SOURCE) --source-name synthetic --warehouse warehouse/cda.duckdb

dbt-build:  ## run models + seeds + all tests
	$(DBT) deps || true
	$(DBT) build --profiles-dir .

dbt-docs:
	$(DBT) docs generate --profiles-dir .

report:
	$(PY) -m pipelines.report --warehouse warehouse/cda.duckdb --out reports/dashboard.html

all: lint test synth load dbt-build report

clean:
	rm -rf analytics/target analytics/logs warehouse/*.duckdb warehouse/*.db reports/*.html
