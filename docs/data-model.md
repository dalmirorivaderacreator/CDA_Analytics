# Data model

## Sources (`raw` schema)

| Table | Grain | Notes |
|---|---|---|
| `raw.cases` | one case (a chain of phases sharing `X-Case-Id`) | `channel`: `api` or `ui` |
| `raw.api_requests` | one instrumented HTTP request | phase, status code, duration |
| `raw.llm_calls` | one logical LLM call (after retries) | model, attempts, latency, tokens, outcome, purpose |
| `raw.gate_checks` | one Poka-Yoke gate evaluation | passed, number and names of missing fields |

All tables carry `source_system` (`app` or `synthetic`). `phase_records` (request/response payloads) is deliberately **not** extracted.

## Marts

- **Dimensions:** `dim_date`, `dim_phase`, `dim_outcome`, `dim_model` (from seed registry + observed models).
- **Facts:** `fct_llm_calls` (priced calls), `fct_api_requests`, `fct_gate_checks` (with attempt rank), `fct_cases` (one row per case with phase-completion flags, hours to closure and cost).
- **KPI marts:** `mart_daily_llm_reliability`, `mart_model_comparison`, `mart_phase_funnel_weekly`, `mart_gate_friction_weekly`, `mart_gate_missing_fields_weekly`.

## Lineage

```
raw.* ─► stg_cda__{cases, api_requests, llm_calls, gate_checks}
            ├─► int_llm_calls_priced (+ seed_model_pricing) ─► fct_llm_calls ─► mart_daily_llm_reliability, mart_model_comparison
            ├─► int_cases_phase_summary ─► fct_cases ─► mart_phase_funnel_weekly
            └─► int_gate_checks_ranked ─► fct_gate_checks ─► mart_gate_friction_weekly, mart_gate_missing_fields_weekly
```

Run `make dbt-docs` and open `analytics/target/index.html` for the interactive graph.

## Quality strategy

- **Generic tests** on keys, relationships and accepted values (including custom `expression_is_true`, `unique_combination`, `not_negative`, `value_between`).
- **Contracts** on all marts: column names and types cannot drift silently.
- **Singular tests** in `analytics/tests/` encode domain invariants: gate never bypassed, gate result consistent with missing fields, unreached LLM calls carry no tokens, failed calls map to an error status, funnel not inflated (warn).
- **Unit tests** on intermediate models with mocked inputs.
- **Source freshness**: warn after 1 day, error after 30 days (relevant for the live `app` source).
