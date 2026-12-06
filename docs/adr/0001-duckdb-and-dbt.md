# ADR 0001: DuckDB warehouse with dbt Core

**Status:** accepted

**Context.** We need an analytics layer with tested, documented, versioned transformations. Data volume is small (thousands of rows per day), the team is small, and the project must run on a laptop and in CI without cloud accounts.

**Decision.** Use DuckDB as the warehouse and dbt Core (dbt-duckdb) for transformations.

**Consequences.** Zero infrastructure, fast CI, full dbt feature set (contracts, unit tests, exposures). The SQL is portable to Snowflake/BigQuery/Postgres with small dialect changes (`date_trunc`, `quantile_cont`, `filter`). DuckDB is single-writer: concurrent loads and builds must be serialized. If volume or concurrency grows, swap the adapter and keep the models.
