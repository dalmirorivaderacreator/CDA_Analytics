-- Grain: one row per IS / IS NOT gate evaluation.
select
    gate_check_key,
    case_key,
    checked_date as date_key,
    source_system,
    checked_at,
    cast(attempt_number as integer) as attempt_number,
    passed,
    n_missing,
    missing_fields_list,
    attempt_number = 1 as is_first_attempt,
    case_eventually_passed
from {{ ref('int_gate_checks_ranked') }}
