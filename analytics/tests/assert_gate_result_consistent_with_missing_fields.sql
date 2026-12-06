-- Domain invariant: a gate check passes if and only if no field is missing.
select gate_check_key, passed, n_missing
from {{ ref('fct_gate_checks') }}
where (passed and n_missing <> 0) or (not passed and n_missing = 0)
