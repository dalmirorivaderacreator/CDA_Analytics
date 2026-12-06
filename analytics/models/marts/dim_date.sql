-- Grain: one row per calendar day covering the observed data range (+/- 7 days).
with bounds as (
    select min(created_date) as min_d, max(created_date) as max_d from {{ ref('stg_cda__cases') }}
),
days as (
    select cast(unnest(generate_series(min_d - interval 7 day, max_d + interval 7 day, interval 1 day)) as date) as d
    from bounds
)
select
    d as date_day,
    cast(extract(year from d) as integer) as year_number,
    cast(extract(month from d) as integer) as month_number,
    cast(date_trunc('week', d) as date) as week_start,
    cast(date_trunc('month', d) as date) as month_start,
    cast(isodow(d) as integer) as iso_day_of_week,
    dayname(d) as day_name,
    isodow(d) >= 6 as is_weekend
from days
