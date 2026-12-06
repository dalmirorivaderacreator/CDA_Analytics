# ADR 0007: Model pricing as a dbt seed with placeholder values

**Status:** accepted

**Context.** Cost per call needs prices per model, which change over time and are not available to the application at runtime.

**Decision.** Keep prices in `seed_model_pricing.csv`, joined in `int_llm_calls_priced`. Values in the repository are illustrative placeholders.

**Consequences.** Prices are versioned and reviewable. Cost figures are not trustworthy until the seed is filled from the provider's price list; the dashboard note says so.
