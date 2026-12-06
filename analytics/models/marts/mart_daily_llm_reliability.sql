-- Grain: date x model x phase. The reliability / latency / cost KPI table for the LLM dependency.
select
    f.date_key,
    m.model,
    f.phase,
    cast(count(*) as bigint) as calls,
    cast(count(*) filter (where f.is_success) as bigint) as successful_calls,
    cast(count(*) filter (where not f.is_success) as bigint) as failed_calls,
    cast(count(*) filter (where f.is_retried) as bigint) as retried_calls,
    cast(count(*) filter (where f.outcome = 'rate_limited') as bigint) as rate_limited_calls,
    cast(count(*) filter (where f.outcome in ('schema_violation', 'semantic_violation', 'invalid_json')) as bigint) as model_quality_failures,
    cast(count(*) filter (where f.is_success) as double) / count(*) as success_rate,
    cast(count(*) filter (where f.is_retried) as double) / count(*) as retry_rate,
    cast(quantile_cont(f.latency_ms, 0.5) as double) as p50_latency_ms,
    cast(quantile_cont(f.latency_ms, 0.95) as double) as p95_latency_ms,
    cast(coalesce(sum(f.total_tokens), 0) as bigint) as total_tokens,
    cast(coalesce(sum(f.cost_usd), 0) as double) as total_cost_usd
from {{ ref('fct_llm_calls') }} as f
inner join {{ ref('dim_model') }} as m using (model_key)
group by f.date_key, m.model, f.phase
