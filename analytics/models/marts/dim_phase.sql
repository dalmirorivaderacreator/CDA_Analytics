select
    phase,
    cast(phase_order as integer) as phase_order,
    short_code,
    eight_d_step,
    phase_name
from {{ ref('seed_phase') }}
