-- Grain: one row per case. Pivots request history into per-phase completion timestamps
-- and request counts. The phase list comes from var('phases').
select
    case_key,
    count(*) as total_requests,
    count(*) filter (where not is_success) as failed_requests,
    {% for p in var('phases') -%}
    min(created_at) filter (where phase = '{{ p.code }}' and is_success) as {{ p.short }}_completed_at,
    count(*) filter (where phase = '{{ p.code }}') as {{ p.short }}_requests{{ "," if not loop.last }}
    {% endfor %}
from {{ ref('stg_cda__api_requests') }}
group by case_key
