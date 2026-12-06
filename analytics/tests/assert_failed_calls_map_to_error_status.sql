-- Success <=> HTTP 200 for LLM calls; failures must carry a non-200 status.
select llm_call_key, outcome, http_status
from {{ ref('fct_llm_calls') }}
where (is_success and http_status <> 200) or (not is_success and http_status = 200)
