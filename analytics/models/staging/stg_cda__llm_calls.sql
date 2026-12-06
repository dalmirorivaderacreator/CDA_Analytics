select
    {{ surrogate_key(['source_system', 'id']) }} as llm_call_key,
    {{ surrogate_key(['source_system', 'case_id']) }} as case_key,
    source_system,
    id as source_id,
    phase,
    purpose,
    model,
    started_at,
    cast(started_at as date) as started_date,
    latency_ms,
    attempts,
    outcome,
    http_status,
    prompt_tokens,
    completion_tokens,
    total_tokens
from {{ source('raw', 'llm_calls') }}
