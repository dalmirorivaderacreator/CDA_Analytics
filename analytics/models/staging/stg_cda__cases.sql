select
    {{ surrogate_key(['source_system', 'case_id']) }} as case_key,
    source_system,
    case_id,
    created_at,
    cast(created_at as date) as created_date,
    channel,
    source_system = 'synthetic' as is_synthetic,
    _loaded_at
from {{ source('raw', 'cases') }}
