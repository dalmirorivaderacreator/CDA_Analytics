-- Grain: one row per logical LLM call (after retries).
select
    llm_call_key,
    case_key,
    started_date as date_key,
    {{ surrogate_key(['model']) }} as model_key,
    source_system,
    phase,
    purpose,
    outcome,
    started_at,
    latency_ms,
    cast(latency_ms / 1000.0 as double) as latency_seconds,
    attempts,
    retries,
    http_status,
    prompt_tokens,
    completion_tokens,
    total_tokens,
    cast(cost_usd as double) as cost_usd,
    outcome = 'success' as is_success,
    attempts > 1 as is_retried
from {{ ref('int_llm_calls_priced') }}
