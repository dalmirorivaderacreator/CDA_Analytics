-- Domain invariant: the IS / IS NOT gate is never bypassed.
-- Every root-cause (D4) LLM call must belong to a case with at least one PASSED gate check.
select c.llm_call_key, c.case_key
from {{ ref('fct_llm_calls') }} as c
where c.purpose = 'D4_root_cause'
  and not exists (
      select 1 from {{ ref('fct_gate_checks') }} as g
      where g.case_key = c.case_key and g.passed
  )
