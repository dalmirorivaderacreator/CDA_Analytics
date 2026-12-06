# ADR 0005: Deterministic synthetic data with embedded behaviours

**Status:** accepted

**Context.** The product has no production history, yet the analytics layer must be developed, tested and demonstrated.

**Decision.** `pipelines/generate_synthetic.py` simulates six months of usage with seed 42: adoption growth, weekday and night seasonality, five spike days, a model migration at ~55% of the period, gate rejection trending down, funnel drop-off and UI retries. Rows are loaded with `source_system = 'synthetic'` and the dashboard shows a banner when such rows are present.

**Consequences.** Models and tests are exercised against realistic patterns, and the build is reproducible. Findings are illustrative, never evidence about real users; the banner, README and `is_synthetic` flag make that explicit.
