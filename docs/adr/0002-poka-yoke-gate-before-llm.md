# ADR 0002: Deterministic Poka-Yoke gate before any LLM call

**Status:** accepted

**Context.** An LLM given an incomplete IS / IS NOT matrix will invent the missing facts and produce a plausible but ungrounded root cause.

**Decision.** `validate_matrix_completeness` runs before the model is called; failure returns HTTP 422 `MATRIX_INCOMPLETE` with `missing_fields`. The engine re-validates (defense in depth). Every evaluation is recorded as a `gate_check`.

**Consequences.** No tokens are spent on invalid input, and invalid input never reaches the model. The gate is observable: friction (first-attempt rejection rate, most-missed fields) is a product metric, and the invariant "an LLM call for diagnosis is never preceded by a failed gate" is a dbt test (`assert_gate_never_bypassed`).
