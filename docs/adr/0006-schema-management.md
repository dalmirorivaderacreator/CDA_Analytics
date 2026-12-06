# ADR 0006: `create_all` now, migrations later

**Status:** accepted (revisit before production)

**Context.** The operational schema was small and evolving quickly; the loader reads a fixed set of columns.

**Decision.** Create tables with SQLAlchemy `create_all` and keep the extraction registry (`TableSpec`) as the explicit contract with the warehouse. Adopt Alembic before the first production deployment.

**Consequences.** Fast iteration now. Any column change must be mirrored in the loader and the dbt sources; source tests and contracts catch drift in CI.
