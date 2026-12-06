-- Grain: one row per gate evaluation. Adds the attempt order within a case and whether
-- the operator eventually got through the gate.
select
    gate_check_key,
    case_key,
    source_system,
    checked_at,
    checked_date,
    passed,
    n_missing,
    missing_fields_list,
    row_number() over (partition by case_key order by checked_at, source_id) as attempt_number,
    bool_or(passed) over (partition by case_key) as case_eventually_passed
from {{ ref('stg_cda__gate_checks') }}
