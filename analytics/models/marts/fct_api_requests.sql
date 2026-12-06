-- Grain: one row per instrumented API request (includes 4xx/5xx).
select
    api_request_key,
    case_key,
    created_date as date_key,
    source_system,
    phase,
    http_status,
    is_success,
    duration_ms,
    created_at
from {{ ref('stg_cda__api_requests') }}
