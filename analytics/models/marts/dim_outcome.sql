select
    outcome,
    cast(is_failure as boolean) as is_failure,
    cast(is_retryable as boolean) as is_retryable,
    failure_category,
    description
from {{ ref('seed_outcome') }}
