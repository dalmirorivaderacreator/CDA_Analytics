# Metrics catalog

| Metric | Definition | Model |
|---|---|---|
| LLM success rate | calls with outcome `success` ÷ all logical LLM calls | `mart_daily_llm_reliability`, `mart_model_comparison` |
| Model-quality failure rate | calls ending `invalid_json`, `schema_violation` or `semantic_violation` ÷ calls | `mart_model_comparison` |
| Median / p95 latency | p50 / p95 of end-to-end latency over successful calls, retries included | `fct_llm_calls` |
| Cost per successful call | estimated cost of **all** calls (failed ones burn tokens) ÷ successful calls; prices are placeholders | `mart_model_comparison` |
| Gate first-attempt rejection rate | share of first IS / IS NOT submissions of a case rejected by the Poka-Yoke gate | `mart_gate_friction_weekly` |
| Cases abandoned at gate | distinct cases that never passed the gate, counted in the weeks where they had gate checks | `mart_gate_friction_weekly` |
| Missing-field frequency | times each of the 8 matrix fields was missing in rejected submissions | `mart_gate_missing_fields_weekly` |
| Case funnel | cases completing each phase at least once; operators may skip phases, so stages are not strictly nested | `mart_phase_funnel_weekly`, `fct_cases` |
| Full-cycle rate | cases that completed D3, D2/D4, D5/D6 and D7/D8 ÷ cases | `fct_cases` |
| Hours to closure | hours from case creation to completion of D7/D8 (null if never closed) | `fct_cases` |

Weekly series hide partial weeks and weeks below a minimum sample (30 calls, 15 first attempts) to avoid false trends.
