-- Calls that never reached the model (capacity / connection errors) cannot have token usage.
select llm_call_key, outcome
from {{ ref('fct_llm_calls') }}
where outcome in ('rate_limited', 'connection_error', 'provider_error', 'not_configured')
  and (prompt_tokens is not null or completion_tokens is not null)
