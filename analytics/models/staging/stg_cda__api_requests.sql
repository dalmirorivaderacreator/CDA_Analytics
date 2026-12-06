select
    {{ surrogate_key(['source_system', 'id']) }} as api_request_key,
    {{ surrogate_key(['source_system', 'case_id']) }} as case_key,
    source_system,
    id as source_id,
    phase,
    http_status,
    http_status between 200 and 299 as is_success,
    duration_ms,
    created_at,
    cast(created_at as date) as created_date
from {{ source('raw', 'api_requests') }}
