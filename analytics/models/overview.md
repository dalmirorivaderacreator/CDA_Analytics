{% docs __overview__ %}
# CDA Analytics

Analytics engineering layer for **Cognitive Decision Architecture (CDA)**: operational telemetry from the
crisis-management API, modeled as a dimensional warehouse.

**Layers**: `raw` (loaded as-is) -> `staging` (typed, keyed, renamed views) -> `intermediate` (reusable
business logic) -> `marts` (contracted dimensions, facts and KPI tables).

**Privacy by design**: incident text and LLM payloads never reach the warehouse.
**Synthetic data**: rows with `source_system = 'synthetic'` come from `pipelines/generate_synthetic.py`.
{% enddocs %}

{% docs success_rate %}
Share of LLM calls whose final outcome is `success` (valid JSON that matched the Pydantic schema),
after provider retries. Failures include provider capacity (`rate_limited`, `connection_error`,
`provider_error`) and model quality (`invalid_json`, `schema_violation`, `semantic_violation`).
{% enddocs %}

{% docs gate_rejection %}
The Poka-Yoke gate rejects an IS / IS NOT matrix (HTTP 422) when any of the 8 fields is empty. A rejection
costs no LLM call. `first_attempt_rejection_rate` is the cleanest learning signal: operators who
learn the method stop leaving fields blank.
{% enddocs %}

{% docs full_cycle %}
A case is a **full cycle** when all four phases (D3, D2/D4, D5/D6, D7/D8) completed successfully at least once.
{% enddocs %}
