# ADR 0004: Payloads never leave the operational database

**Status:** accepted

**Context.** Incident descriptions may contain sensitive operational or personal information.

**Decision.** Telemetry tables store metrics, ids, outcomes and field *names* only. `phase_records` (payloads) is excluded from the loader, and a test asserts that analytics tables have no payload-like columns.

**Consequences.** The warehouse can be shared widely. Analyses that need text (for example prompt quality review) must be done on the operational database under its own access controls.
