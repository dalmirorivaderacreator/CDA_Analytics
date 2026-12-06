-- Grain: one row per model. Supports the "did the model migration help?" question.
-- cost_per_successful_call_usd includes the cost of failed calls that still burned tokens.
select
    m.model,
    m.provider,
    m.first_seen_at,
    m.last_seen_at,
    cast(count(*) as bigint) as calls,
    cast(count(*) filter (where f.is_success) as double) / count(*) as success_rate,
    cast(count(*) filter (where f.outcome = 'rate_limited') as double) / count(*) as rate_limit_rate,
    cast(count(*) filter (where f.outcome in ('schema_violation', 'semantic_violation', 'invalid_json')) as double) / count(*) as model_quality_failure_rate,
    cast(quantile_cont(f.latency_ms, 0.5) filter (where f.is_success) as double) as p50_latency_ms,
    cast(quantile_cont(f.latency_ms, 0.95) filter (where f.is_success) as double) as p95_latency_ms,
    cast(avg(f.completion_tokens) filter (where f.is_success) as double) as avg_completion_tokens,
    cast(sum(f.cost_usd) / nullif(count(*) filter (where f.is_success), 0) as double) as cost_per_successful_call_usd
from {{ ref('fct_llm_calls') }} as f
inner join {{ ref('dim_model') }} as m using (model_key)
group by m.model, m.provider, m.first_seen_at, m.last_seen_at
