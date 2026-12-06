-- Grain: one row per incident case. The central entity for funnel and cycle-time analysis.
with cases as (
    select * from {{ ref('stg_cda__cases') }}
),
phases as (
    select * from {{ ref('int_cases_phase_summary') }}
),
gates as (
    select
        case_key,
        cast(count(*) as integer) as gate_checks,
        cast(count(*) filter (where not passed) as integer) as gate_rejections,
        bool_or(passed) filter (where attempt_number = 1) as first_gate_attempt_passed
    from {{ ref('int_gate_checks_ranked') }}
    group by case_key
),
llm as (
    select
        case_key,
        cast(count(*) as integer) as llm_calls,
        cast(sum(retries) as integer) as llm_retries,
        cast(sum(cost_usd) as double) as llm_cost_usd,
        cast(sum(latency_ms) / 1000.0 as double) as llm_seconds
    from {{ ref('int_llm_calls_priced') }}
    group by case_key
),
joined as (
    select
        c.*,
        cast(coalesce(p.total_requests, 0) as integer) as total_requests,
        cast(coalesce(p.failed_requests, 0) as integer) as failed_requests,
        p.d3_completed_at, p.d2_completed_at, p.d5_completed_at, p.d7_completed_at,
        coalesce(g.gate_checks, 0) as gate_checks,
        coalesce(g.gate_rejections, 0) as gate_rejections,
        g.first_gate_attempt_passed,
        coalesce(l.llm_calls, 0) as llm_calls,
        coalesce(l.llm_retries, 0) as llm_retries,
        coalesce(l.llm_cost_usd, 0.0) as llm_cost_usd,
        coalesce(l.llm_seconds, 0.0) as llm_seconds
    from cases as c
    left join phases as p using (case_key)
    left join gates as g using (case_key)
    left join llm as l using (case_key)
)
select
    case_key,
    source_system,
    case_id,
    created_at,
    created_date,
    channel,
    is_synthetic,
    total_requests,
    failed_requests,
    failed_requests > 0 as had_failed_request,
    d3_completed_at is not null as completed_d3,
    d2_completed_at is not null as completed_d2,
    d5_completed_at is not null as completed_d5,
    d7_completed_at is not null as completed_d7,
    cast(
        (d3_completed_at is not null)::int + (d2_completed_at is not null)::int
        + (d5_completed_at is not null)::int + (d7_completed_at is not null)::int as integer
    ) as phases_completed,
    cast(case
        when d7_completed_at is not null then 4
        when d5_completed_at is not null then 3
        when d2_completed_at is not null then 2
        when d3_completed_at is not null then 1
        else 0 end as integer) as furthest_phase_order,
    d3_completed_at is not null and d2_completed_at is not null
        and d5_completed_at is not null and d7_completed_at is not null as is_full_cycle,
    date_diff('minute', created_at, d3_completed_at) as minutes_to_containment,
    date_diff('minute', created_at, d2_completed_at) as minutes_to_diagnosis,
    cast(date_diff('minute', created_at, d7_completed_at) / 60.0 as double) as hours_to_closure,
    gate_checks,
    gate_rejections,
    first_gate_attempt_passed,
    llm_calls,
    llm_retries,
    llm_cost_usd,
    llm_seconds
from joined
