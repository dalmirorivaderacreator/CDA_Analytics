select
    {{ surrogate_key(['source_system', 'id']) }} as gate_check_key,
    {{ surrogate_key(['source_system', 'case_id']) }} as case_key,
    source_system,
    id as source_id,
    checked_at,
    cast(checked_at as date) as checked_date,
    passed,
    n_missing,
    coalesce(from_json(missing_fields, '["VARCHAR"]'), cast([] as varchar[])) as missing_fields_list
from {{ source('raw', 'gate_checks') }}
