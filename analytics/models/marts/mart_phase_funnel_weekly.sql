-- Grain: case-creation week x channel. Cohort funnel across the 4 phases.
select
    cast(date_trunc('week', created_at) as date) as week_start,
    channel,
    cast(count(*) as bigint) as cases,
    cast(count(*) filter (where completed_d3) as bigint) as cases_completed_d3,
    cast(count(*) filter (where completed_d2) as bigint) as cases_completed_d2,
    cast(count(*) filter (where completed_d5) as bigint) as cases_completed_d5,
    cast(count(*) filter (where completed_d7) as bigint) as cases_completed_d7,
    cast(count(*) filter (where completed_d3) as double) / count(*) as d3_reach_rate,
    cast(count(*) filter (where completed_d2) as double) / count(*) as d2_reach_rate,
    cast(count(*) filter (where completed_d5) as double) / count(*) as d5_reach_rate,
    cast(count(*) filter (where completed_d7) as double) / count(*) as d7_reach_rate,
    cast(count(*) filter (where is_full_cycle) as double) / count(*) as full_cycle_rate,
    cast(median(hours_to_closure) as double) as median_hours_to_closure
from {{ ref('fct_cases') }}
group by 1, 2
