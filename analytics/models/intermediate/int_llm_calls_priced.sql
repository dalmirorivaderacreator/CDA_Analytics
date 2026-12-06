-- Grain: one row per LLM call. Adds retries and an estimated USD cost using the price
-- that was effective on the call date (slowly-changing seed).
select
    c.llm_call_key,
    c.case_key,
    c.source_system,
    c.phase,
    c.purpose,
    c.model,
    c.started_at,
    c.started_date,
    c.latency_ms,
    c.attempts,
    c.attempts - 1 as retries,
    c.outcome,
    c.http_status,
    c.prompt_tokens,
    c.completion_tokens,
    c.total_tokens,
    (c.prompt_tokens * p.input_usd_per_mtok + c.completion_tokens * p.output_usd_per_mtok) / 1000000.0 as cost_usd
from {{ ref('stg_cda__llm_calls') }} as c
left join {{ ref('seed_model_pricing') }} as p
    on c.model = p.model
   and c.started_date >= p.valid_from
   and (p.valid_to is null or c.started_date <= p.valid_to)
