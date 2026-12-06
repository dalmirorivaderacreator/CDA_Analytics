-- Grain: week. How often the Poka-Yoke gate stops operators, and whether they learn.
select
    cast(date_trunc('week', checked_at) as date) as week_start,
    cast(count(*) as bigint) as checks,
    cast(count(*) filter (where not passed) as bigint) as rejected_checks,
    cast(count(*) filter (where not passed) as double) / count(*) as rejection_rate,
    cast(count(*) filter (where is_first_attempt) as bigint) as first_attempt_checks,
    cast(count(*) filter (where is_first_attempt and not passed) as bigint) as first_attempt_rejections,
    cast(count(*) filter (where is_first_attempt and not passed) as double)
        / nullif(count(*) filter (where is_first_attempt), 0) as first_attempt_rejection_rate,
    cast(avg(n_missing) filter (where not passed) as double) as avg_missing_fields_per_rejection,
    cast(count(distinct case_key) filter (where not case_eventually_passed) as bigint) as cases_abandoned_at_gate
from {{ ref('fct_gate_checks') }}
group by 1
