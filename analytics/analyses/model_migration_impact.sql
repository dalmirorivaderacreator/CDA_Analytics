-- Ad-hoc analysis: reliability and latency before vs. after the model migration.
-- Compile with `dbt compile --select model_migration_impact`, run the SQL in DuckDB.
select
    model,
    count(*) as calls,
    round(avg(case when is_success then 1.0 else 0.0 end), 4) as success_rate,
    round(quantile_cont(latency_ms, 0.5) filter (where is_success) / 1000.0, 2) as p50_seconds,
    round(quantile_cont(latency_ms, 0.95) filter (where is_success) / 1000.0, 2) as p95_seconds,
    round(sum(cost_usd), 2) as estimated_cost_usd
from {{ ref('fct_llm_calls') }}
inner join {{ ref('dim_model') }} using (model_key)
group by 1
order by min(started_at)
