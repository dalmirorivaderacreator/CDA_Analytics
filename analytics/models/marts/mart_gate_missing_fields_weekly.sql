-- Grain: week x matrix field. Which IS / IS NOT fields operators most often forget.
with exploded as (
    select
        cast(date_trunc('week', checked_at) as date) as week_start,
        unnest(missing_fields_list) as field_name
    from {{ ref('fct_gate_checks') }}
    where not passed
)
select
    week_start,
    field_name,
    case
        when field_name like '%how_much' then 'HOW MUCH'
        when field_name like '%where' then 'WHERE'
        when field_name like '%when' then 'WHEN'
        else 'WHAT'
    end as dimension,
    case when field_name like 'is_not_%' then 'IS NOT' else 'IS' end as side,
    cast(count(*) as bigint) as times_missing
from exploded
group by week_start, field_name
