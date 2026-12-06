-- Warn-level: a case that completed a later phase but not an earlier one means the operator
-- skipped phases (allowed by the API). Large counts would suggest a telemetry gap.
{{ config(severity='warn', warn_if='>200') }}
select case_key
from {{ ref('fct_cases') }}
where (completed_d7 and not completed_d5) or (completed_d5 and not completed_d2)
